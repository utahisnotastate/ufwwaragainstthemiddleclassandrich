/**
 * UFW Apex Golden Master — Domain 2 Imaging (M5Stack CoreS3)
 *
 * SAFETY — BENCH / PHANTOM ONLY:
 *   - NIR lock-in, EIT injection, and chamber PWM are for saline phantoms and
 *     colorimetric test rigs on an isolated bench.
 *   - NOT approved for human tissue, clinical diagnosis, or therapy without
 *     IEC 60601-1 galvanic isolation, interlocks, and regulatory review.
 *
 * Modes (USB-CDC CLI):
 *   MODE NIR     — 32 kHz ADC lock-in on BPW34 (850 nm bench path)
 *   MODE EIT     — AD9833 2 kHz sine + MCP23017 electrode mux scan
 *   MODE SPEC    — AS7341 10-channel spectral read
 *   MODE CHAMBER — 660/850 nm LED PWM duty (phantom rollback lighting only)
 *   ZERO         — zero I/Q lock-in offsets
 *   DUTY <0-255> — chamber PWM duty
 */

#include <Arduino.h>
#include <Wire.h>
#include <M5Unified.h>

#include <Adafruit_AS7341.h>

#include <atomic>
#include <cmath>
#include <cstring>
#include <strings.h>

#include "esp_adc/adc_continuous.h"
#include "driver/gpio.h"

// ---------------------------------------------------------------------------
// Pin map (see docs/DOMAIN2_BOM_WIRING.md)
// ---------------------------------------------------------------------------
static constexpr int PIN_AD9833_FSYNC = 10;
static constexpr int PIN_AD9833_SCLK = 15;
static constexpr int PIN_AD9833_MOSI = 16;

static constexpr int PIN_MCP23017_INT = -1;  // optional

static constexpr int PIN_NIR_ADC = 9;
static constexpr int PIN_LED_660 = 11;
static constexpr int PIN_LED_850 = 12;
static constexpr int PIN_LED_CHAMBER = 13;

static constexpr uint8_t MCP23017_ADDR = 0x20;

static constexpr uint32_t EIT_DRIVE_HZ = 2000;
static constexpr uint32_t NIR_LOCKIN_HZ = 32000;
static constexpr uint32_t TELEMETRY_MS = 250;

enum class RunMode : uint8_t {
    NIR_LOCKIN = 0,
    EIT_SCAN,
    SPEC_AS7341,
    CHAMBER_PWM,
};

static std::atomic<RunMode> g_mode{RunMode::NIR_LOCKIN};
static std::atomic<uint8_t> g_chamber_duty{32};
static std::atomic<float> g_i_offset{0.0f};
static std::atomic<float> g_q_offset{0.0f};
static std::atomic<float> g_lockin_i{0.0f};
static std::atomic<float> g_lockin_q{0.0f};
static std::atomic<bool> g_adc_dma_ok{false};

static Adafruit_AS7341 g_as7341;
static char g_cmd_buf[96];
static size_t g_cmd_len = 0;

// ---------------------------------------------------------------------------
// AD9833 (bit-banged SPI) — 2 kHz sine for bench EIT injection
// ---------------------------------------------------------------------------
static void ad9833Write(uint16_t word) {
    digitalWrite(PIN_AD9833_FSYNC, LOW);
    for (int i = 15; i >= 0; --i) {
        digitalWrite(PIN_AD9833_SCLK, LOW);
        digitalWrite(PIN_AD9833_MOSI, (word >> i) & 1);
        digitalWrite(PIN_AD9833_SCLK, HIGH);
    }
    digitalWrite(PIN_AD9833_FSYNC, HIGH);
}

static void ad9833InitSine(uint32_t hz) {
    pinMode(PIN_AD9833_FSYNC, OUTPUT);
    pinMode(PIN_AD9833_SCLK, OUTPUT);
    pinMode(PIN_AD9833_MOSI, OUTPUT);
    digitalWrite(PIN_AD9833_FSYNC, HIGH);

    ad9833Write(0x2100);  // reset, 16-bit, B28
    const uint32_t mclk = 25000000UL;
    uint32_t ftw = (hz * (1UL << 28)) / mclk;
    uint16_t lsb = (ftw & 0x3FFF) | 0x4000;
    uint16_t msb = ((ftw >> 14) & 0x3FFF) | 0x4000;
    ad9833Write(lsb);
    ad9833Write(msb);
    ad9833Write(0x2000);  // sine, exit reset
}

// ---------------------------------------------------------------------------
// MCP23017 mux helpers (EIT electrode / injection routing)
// ---------------------------------------------------------------------------
static bool mcp23017Write(uint8_t reg, uint8_t val) {
    Wire.beginTransmission(MCP23017_ADDR);
    Wire.write(reg);
    Wire.write(val);
    return Wire.endTransmission() == 0;
}

static bool mcp23017Read(uint8_t reg, uint8_t& val) {
    Wire.beginTransmission(MCP23017_ADDR);
    Wire.write(reg);
    if (Wire.endTransmission(false) != 0) {
        return false;
    }
    if (Wire.requestFrom((int)MCP23017_ADDR, 1) != 1) {
        return false;
    }
    val = Wire.read();
    return true;
}

static bool mcp23017Begin() {
    if (!mcp23017Write(0x0A, 0x00)) {  // IODIRA all outputs
        return false;
    }
    if (!mcp23017Write(0x0B, 0x00)) {  // IODIRB all outputs
        return false;
    }
    mcp23017Write(0x12, 0x00);
    mcp23017Write(0x13, 0x00);
    return true;
}

static bool mcp23017SelectElectrode(uint8_t idx) {
    const uint8_t mask = static_cast<uint8_t>(1U << (idx & 7));
    if (idx < 8) {
        return mcp23017Write(0x12, mask);
    }
    return mcp23017Write(0x13, mask);
}

// ---------------------------------------------------------------------------
// AS7341 spectral reader
// ---------------------------------------------------------------------------
static bool as7341Begin() {
    if (!g_as7341.begin()) {
        return false;
    }
    g_as7341.setATIME(100);
    g_as7341.setASTEP(999);
    g_as7341.setGain(AS7341_GAIN_256X);
    return true;
}

static void as7341Emit() {
    g_as7341.startReading();
    uint16_t c[10];
    for (int i = 0; i < 10; ++i) {
        c[i] = g_as7341.readChannel(static_cast<adafruit_as7341_channel_t>(i));
    }
    Serial.print("SPEC,");
    for (int i = 0; i < 10; ++i) {
        Serial.print(c[i]);
        if (i < 9) {
            Serial.print(",");
        }
    }
    Serial.println();
}

// ---------------------------------------------------------------------------
// 32 kHz lock-in — prefer ADC continuous DMA; fallback to analogRead burst
// ---------------------------------------------------------------------------
static adc_continuous_handle_t g_adc_handle = nullptr;
static uint8_t g_adc_frame[256];
static constexpr adc_channel_t ADC_CH = ADC_CHANNEL_8;  // GPIO9 on S3

static bool lockinAdcDmaBegin() {
    adc_continuous_handle_cfg_t hcfg = {};
    hcfg.max_store_buf_size = 4096;
    hcfg.conv_frame_size = sizeof(g_adc_frame);

    adc_continuous_config_t ccfg = {};
    ccfg.sample_freq_hz = NIR_LOCKIN_HZ;
    ccfg.conv_mode = ADC_CONV_SINGLE_UNIT_1;
    ccfg.format = ADC_DIGI_OUTPUT_FORMAT_TYPE2;

    adc_digi_pattern_config_t pattern = {};
    pattern.atten = ADC_ATTEN_DB_12;
    pattern.channel = ADC_CH;
    pattern.unit = ADC_UNIT_1;
    pattern.bit_width = ADC_BITWIDTH_12;
    ccfg.pattern_num = 1;
    ccfg.adc_pattern = &pattern;

    if (adc_continuous_new_handle(&hcfg, &g_adc_handle) != ESP_OK) {
        return false;
    }
    if (adc_continuous_config(g_adc_handle, &ccfg) != ESP_OK) {
        return false;
    }
    if (adc_continuous_start(g_adc_handle) != ESP_OK) {
        return false;
    }
    return true;
}

static void lockinAdcDmaStop() {
    if (g_adc_handle) {
        adc_continuous_stop(g_adc_handle);
        adc_continuous_deinit(g_adc_handle);
        g_adc_handle = nullptr;
    }
}

static void lockinProcessSamples(const int* raw, size_t n) {
    static uint32_t phase = 0;
    double si = 0.0;
    double sq = 0.0;
    for (size_t i = 0; i < n; ++i) {
        const float v = static_cast<float>(raw[i]);
        const float phi = static_cast<float>(phase) * 2.0f * static_cast<float>(M_PI) / static_cast<float>(NIR_LOCKIN_HZ);
        si += v * cosf(phi);
        sq += v * sinf(phi);
        ++phase;
    }
    const float scale = 2.0f / static_cast<float>(n);
    g_lockin_i.store(static_cast<float>(si) * scale - g_i_offset.load());
    g_lockin_q.store(static_cast<float>(sq) * scale - g_q_offset.load());
}

static void lockinBurstFallback(size_t samples = 512) {
    static int buf[512];
    const size_t n = min(samples, sizeof(buf) / sizeof(buf[0]));
    for (size_t i = 0; i < n; ++i) {
        buf[i] = analogRead(PIN_NIR_ADC);
        delayMicroseconds(31);  // ~32 kHz best-effort without continuous ADC
    }
    lockinProcessSamples(buf, n);
}

static void taskLockIn(void* arg) {
    (void)arg;
    pinMode(PIN_NIR_ADC, INPUT);

    g_adc_dma_ok = lockinAdcDmaBegin();
    if (!g_adc_dma_ok) {
        Serial.println("# WARN ADC continuous unavailable — lock-in uses analogRead burst");
    }

    int accum[256];
    size_t acc_n = 0;

    for (;;) {
        if (g_mode.load() != RunMode::NIR_LOCKIN) {
            vTaskDelay(pdMS_TO_TICKS(20));
            continue;
        }

        if (g_adc_dma_ok && g_adc_handle) {
            uint32_t out_len = 0;
            if (adc_continuous_read(g_adc_handle, g_adc_frame, sizeof(g_adc_frame), &out_len, 50) == ESP_OK) {
                for (uint32_t i = 0; i + sizeof(adc_digi_output_data_t) <= out_len; i += sizeof(adc_digi_output_data_t)) {
                    auto* p = reinterpret_cast<adc_digi_output_data_t*>(&g_adc_frame[i]);
                    if (p->type2.channel == ADC_CH) {
                        const int raw = p->type2.data;
                        accum[acc_n++] = raw;
                        if (acc_n >= sizeof(accum) / sizeof(accum[0])) {
                            lockinProcessSamples(accum, acc_n);
                            acc_n = 0;
                        }
                    }
                }
            }
        } else {
            lockinBurstFallback();
        }
        vTaskDelay(1);
    }
}

// ---------------------------------------------------------------------------
// EIT scan (4-electrode K4 bench placeholder — mux + ADC)
// ---------------------------------------------------------------------------
static float readElectrodeAdc() {
    const int raw = analogRead(PIN_NIR_ADC);
    return (3.3f * raw) / 4095.0f;
}

static void runEitScan() {
    // PHANTOM ONLY — low-voltage bench points; not medical stimulation.
    ad9833InitSine(EIT_DRIVE_HZ);
    float v[4];
    for (uint8_t e = 0; e < 4; ++e) {
        if (!mcp23017SelectElectrode(e)) {
            Serial.printf("# WARN MCP23017 mux failed on electrode %u\n", e);
        }
        delay(4);
        v[e] = readElectrodeAdc();
    }
    Serial.printf("EIT,%.5f,%.5f,%.5f,%.5f\n", v[0], v[1], v[2], v[3]);
}

// ---------------------------------------------------------------------------
// Chamber PWM (660/850 nm — phantom lighting only)
// ---------------------------------------------------------------------------
static void applyChamberPwm() {
    const uint8_t d = g_chamber_duty.load();
    analogWrite(PIN_LED_660, d);
    analogWrite(PIN_LED_850, d);
    analogWrite(PIN_LED_CHAMBER, d);
    Serial.printf("CHAMBER,%u\n", d);
}

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------
static void trimInPlace(char* s) {
    char* p = s;
    while (*p == ' ' || *p == '\t') {
        ++p;
    }
    if (p != s) {
        memmove(s, p, strlen(p) + 1);
    }
    size_t n = strlen(s);
    while (n > 0 && (s[n - 1] == ' ' || s[n - 1] == '\t' || s[n - 1] == '\r' || s[n - 1] == '\n')) {
        s[--n] = '\0';
    }
}

static void handleCli(const char* line) {
    char buf[96];
    strncpy(buf, line, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';
    trimInPlace(buf);
    if (buf[0] == '\0') {
        return;
    }

    if (strncmp(buf, "MODE ", 5) == 0) {
        const char* m = buf + 5;
        if (!strcasecmp(m, "NIR")) {
            g_mode.store(RunMode::NIR_LOCKIN);
        } else if (!strcasecmp(m, "EIT")) {
            g_mode.store(RunMode::EIT_SCAN);
        } else if (!strcasecmp(m, "SPEC")) {
            g_mode.store(RunMode::SPEC_AS7341);
        } else if (!strcasecmp(m, "CHAMBER")) {
            g_mode.store(RunMode::CHAMBER_PWM);
        } else {
            Serial.println("# ERR MODE");
        }
        Serial.printf("# MODE %s\n", m);
        return;
    }

    if (!strcasecmp(buf, "ZERO")) {
        g_i_offset.store(g_lockin_i.load() + g_i_offset.load());
        g_q_offset.store(g_lockin_q.load() + g_q_offset.load());
        Serial.println("# ZERO ok");
        return;
    }

    if (strncmp(buf, "DUTY ", 5) == 0) {
        int d = atoi(buf + 5);
        d = constrain(d, 0, 255);
        g_chamber_duty.store(static_cast<uint8_t>(d));
        applyChamberPwm();
        return;
    }

    Serial.println("# commands: MODE NIR|EIT|SPEC|CHAMBER | ZERO | DUTY <0-255>");
}

static void pollSerial() {
    while (Serial.available()) {
        const char c = static_cast<char>(Serial.read());
        if (c == '\n' || c == '\r') {
            if (g_cmd_len > 0) {
                g_cmd_buf[g_cmd_len] = '\0';
                handleCli(g_cmd_buf);
                g_cmd_len = 0;
            }
        } else if (g_cmd_len + 1 < sizeof(g_cmd_buf)) {
            g_cmd_buf[g_cmd_len++] = c;
        }
    }
}

// ---------------------------------------------------------------------------
// Main loop task (telemetry + mode dispatch)
// ---------------------------------------------------------------------------
static void taskMain(void* arg) {
    (void)arg;
    uint32_t last = 0;
    for (;;) {
        pollSerial();
        const uint32_t now = millis();
        if (now - last >= TELEMETRY_MS) {
            last = now;
            switch (g_mode.load()) {
                case RunMode::NIR_LOCKIN:
                    Serial.printf("NIR,%.6f,%.6f\n", g_lockin_i.load(), g_lockin_q.load());
                    break;
                case RunMode::EIT_SCAN:
                    runEitScan();
                    break;
                case RunMode::SPEC_AS7341:
                    as7341Emit();
                    break;
                case RunMode::CHAMBER_PWM:
                    applyChamberPwm();
                    break;
            }
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

void setup() {
    auto cfg = M5.config();
    M5.begin(cfg);
    Serial.begin(115200);
    delay(400);

    Wire.begin(2, 1);  // external Grove port pins on CoreS3 backpack
    pinMode(PIN_LED_660, OUTPUT);
    pinMode(PIN_LED_850, OUTPUT);
    pinMode(PIN_LED_CHAMBER, OUTPUT);

    Serial.println();
    Serial.println("=== UFW Apex Domain 2 Imaging (CoreS3) ===");
    Serial.println("PHANTOM / BENCH ONLY — see DOMAIN2_BOM_WIRING.md");
    Serial.printf("Board: %s\n", M5.getBoardName());

    if (!mcp23017Begin()) {
        Serial.println("# WARN MCP23017 not detected — EIT mux disabled");
    }
    if (!as7341Begin()) {
        Serial.println("# WARN AS7341 not detected — SPEC mode returns stub");
    } else {
        Serial.println("# AS7341 ready");
    }

    ad9833InitSine(EIT_DRIVE_HZ);
    applyChamberPwm();

    xTaskCreatePinnedToCore(taskLockIn, "lockin", 8192, nullptr, 3, nullptr, 0);
    xTaskCreatePinnedToCore(taskMain, "domain2", 8192, nullptr, 2, nullptr, 1);

    Serial.println("# Default MODE NIR — send MODE EIT|SPEC|CHAMBER over USB-CDC");
}

void loop() {
    vTaskDelay(pdMS_TO_TICKS(1000));
}
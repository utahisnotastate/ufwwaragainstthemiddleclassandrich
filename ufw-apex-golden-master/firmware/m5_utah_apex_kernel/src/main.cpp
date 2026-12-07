/**
 * UFW Apex Golden Master — Domain 1 Kernel (M5Stack CoreS3) v2.0
 * Non-blocking FreeRTOS dual-core energy & resonance bench stack.
 */

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <ArduinoJson.h>
#include <esp_timer.h>
#include <math.h>
#include <cstring>

// ---------------------------------------------------------------------------
// Pin map (Port A / Apex carrier)
// ---------------------------------------------------------------------------
static constexpr gpio_num_t PIN_I2C_SDA = GPIO_NUM_2;
static constexpr gpio_num_t PIN_I2C_SCL = GPIO_NUM_1;
static constexpr gpio_num_t PIN_DDS_SCK = GPIO_NUM_18;
static constexpr gpio_num_t PIN_DDS_MOSI = GPIO_NUM_17;
static constexpr gpio_num_t PIN_DDS_FSYNC = GPIO_NUM_7;
static constexpr gpio_num_t PIN_HBRIDGE_EN = GPIO_NUM_5;
static constexpr gpio_num_t PIN_ULF_GATE = GPIO_NUM_6;
static constexpr gpio_num_t PIN_ADC_TX = GPIO_NUM_8;
static constexpr gpio_num_t PIN_ADC_RX = GPIO_NUM_9;

static constexpr uint8_t INA_ADDR_A = 0x40;
static constexpr uint8_t INA_ADDR_B = 0x41;
static constexpr uint8_t INA_ADDR_C = 0x44;
static constexpr float ULF_HZ = 7.830f;
static constexpr size_t DCT_N = 32;

// ---------------------------------------------------------------------------
// Artifact state machine
// ---------------------------------------------------------------------------
enum class FluxArtifact : uint8_t {
    IDLE = 0,
    TESLA_VEDIC_TELLEGEN,
    PSYCHOTRONIC_ULF,
    RESONANT_BRIDGE,
    ZERO_POINT_GPU_DSP,
};

static FluxArtifact g_artifact = FluxArtifact::IDLE;
static volatile bool g_trackMppt = false;
static volatile uint32_t g_ddsHz = 7830;
static float g_inaBusV[3] = {0, 0, 0};
static float g_inaMA[3] = {0, 0, 0};
static bool g_inaOk[3] = {false, false, false};
static uint32_t g_ulfTicks = 0;
static bool g_ulfLevel = false;
static esp_timer_handle_t g_ulfTimer = nullptr;

static TaskHandle_t g_measTask = nullptr;
static SemaphoreHandle_t g_stateMux = nullptr;

// ---------------------------------------------------------------------------
// INA226 minimal driver
// ---------------------------------------------------------------------------
static bool inaWriteReg(uint8_t addr, uint8_t reg, uint16_t val) {
    Wire1.beginTransmission(addr);
    Wire1.write(reg);
    Wire1.write(static_cast<uint8_t>((val >> 8) & 0xFF));
    Wire1.write(static_cast<uint8_t>(val & 0xFF));
    return Wire1.endTransmission() == 0;
}

static bool inaReadReg(uint8_t addr, uint8_t reg, uint16_t &out) {
    Wire1.beginTransmission(addr);
    Wire1.write(reg);
    if (Wire1.endTransmission(false) != 0) {
        return false;
    }
    if (Wire1.requestFrom(addr, static_cast<uint8_t>(2)) != 2) {
        return false;
    }
    out = static_cast<uint16_t>(Wire1.read() << 8) | Wire1.read();
    return true;
}

static bool inaInit(uint8_t addr) {
    // Config: shunt/bus continuous, 1.1 ms conversion, avg 4
    constexpr uint16_t cfg = 0x4127;
    if (!inaWriteReg(addr, 0x00, cfg)) {
        return false;
    }
    // Calibration for 0.1 ohm, 1 mA LSB (bench default)
    constexpr uint16_t cal = 2560;
    return inaWriteReg(addr, 0x05, cal);
}

static bool inaSample(uint8_t addr, float &busV, float &mA) {
    uint16_t rawBus = 0;
    uint16_t rawCur = 0;
    if (!inaReadReg(addr, 0x02, rawBus) || !inaReadReg(addr, 0x04, rawCur)) {
        return false;
    }
    busV = static_cast<float>(rawBus) * 1.25e-3f;
    int16_t signedCur = static_cast<int16_t>(rawCur);
    mA = static_cast<float>(signedCur) * 0.0625f;
    return true;
}

// ---------------------------------------------------------------------------
// AD9833 DDS (SPI3 / FSPI)
// ---------------------------------------------------------------------------
static SPIClass spiDds(FSPI);

static void ddsWrite(uint16_t word) {
    digitalWrite(PIN_DDS_FSYNC, LOW);
    spiDds.transfer16(word);
    digitalWrite(PIN_DDS_FSYNC, HIGH);
}

static void ddsSetFrequencyHz(uint32_t hz) {
    if (hz < 1) {
        hz = 1;
    }
    if (hz > 12'500'000) {
        hz = 12'500'000;
    }
    // MCLK = 25 MHz typical module
    constexpr uint32_t mclk = 25'000'000UL;
    const uint32_t word = static_cast<uint32_t>((static_cast<uint64_t>(hz) << 28) / mclk);
    const uint16_t lsb = static_cast<uint16_t>(word & 0x3FFF) | 0x4000;
    const uint16_t msb = static_cast<uint16_t>((word >> 14) & 0x3FFF) | 0x4000;
    ddsWrite(0x2100);  // B28, reset
    ddsWrite(lsb);
    ddsWrite(msb);
    ddsWrite(0x2000);  // release reset
}

// ---------------------------------------------------------------------------
// 32-point DCT-II ISTA (on-chip ZPGPU proxy)
// ---------------------------------------------------------------------------
static void dct2(const float *in, float *out) {
    for (size_t k = 0; k < DCT_N; ++k) {
        float sum = 0.0f;
        for (size_t n = 0; n < DCT_N; ++n) {
            sum += in[n] * cosf(static_cast<float>(M_PI) * (n + 0.5f) * k / DCT_N);
        }
        const float scale = (k == 0) ? sqrtf(1.0f / DCT_N) : sqrtf(2.0f / DCT_N);
        out[k] = scale * sum;
    }
}

static void idct2(const float *in, float *out) {
    for (size_t n = 0; n < DCT_N; ++n) {
        float sum = in[0] * sqrtf(1.0f / DCT_N);
        for (size_t k = 1; k < DCT_N; ++k) {
            sum += in[k] * sqrtf(2.0f / DCT_N) *
                   cosf(static_cast<float>(M_PI) * (n + 0.5f) * k / DCT_N);
        }
        out[n] = sum;
    }
}

static void softThreshold(float *coeff, float lam) {
    for (size_t i = 0; i < DCT_N; ++i) {
        const float a = fabsf(coeff[i]);
        const float s = (coeff[i] >= 0.0f) ? 1.0f : -1.0f;
        coeff[i] = s * fmaxf(a - lam, 0.0f);
    }
}

static void zpgpuIstaOnce(const float *samples, float *denoised) {
    float coeff[DCT_N];
    float buf[DCT_N];
    memcpy(buf, samples, sizeof(buf));
    dct2(buf, coeff);
    softThreshold(coeff, 0.08f);
    idct2(coeff, denoised);
}

// ---------------------------------------------------------------------------
// ULF Schumann gate @ 7.830 Hz
// ---------------------------------------------------------------------------
static void IRAM_ATTR ulfTimerCb(void *) {
    g_ulfLevel = !g_ulfLevel;
    digitalWrite(PIN_ULF_GATE, g_ulfLevel ? HIGH : LOW);
    ++g_ulfTicks;
}

static void ulfGateStart() {
    if (g_ulfTimer != nullptr) {
        return;
    }
    const esp_timer_create_args_t args = {
        .callback = &ulfTimerCb,
        .arg = nullptr,
        .dispatch_method = ESP_TIMER_TASK,
        .name = "ulf783",
        .skip_unhandled_events = true,
    };
    esp_timer_create(&args, &g_ulfTimer);
    const int64_t us = static_cast<int64_t>(1e6 / (2.0 * ULF_HZ));
    esp_timer_start_periodic(g_ulfTimer, us);
}

static void ulfGateStop() {
    if (g_ulfTimer) {
        esp_timer_stop(g_ulfTimer);
        esp_timer_delete(g_ulfTimer);
        g_ulfTimer = nullptr;
    }
    digitalWrite(PIN_ULF_GATE, LOW);
    g_ulfLevel = false;
}

// ---------------------------------------------------------------------------
// Artifact helpers
// ---------------------------------------------------------------------------
static const char *artifactName(FluxArtifact a) {
    switch (a) {
        case FluxArtifact::TESLA_VEDIC_TELLEGEN:
            return "TESLA_VEDIC_TELLEGEN";
        case FluxArtifact::PSYCHOTRONIC_ULF:
            return "PSYCHOTRONIC_ULF";
        case FluxArtifact::RESONANT_BRIDGE:
            return "RESONANT_BRIDGE";
        case FluxArtifact::ZERO_POINT_GPU_DSP:
            return "ZERO_POINT_GPU_DSP";
        default:
            return "IDLE";
    }
}

static void applyArtifactOutputs() {
    switch (g_artifact) {
        case FluxArtifact::PSYCHOTRONIC_ULF:
            digitalWrite(PIN_HBRIDGE_EN, HIGH);
            ulfGateStart();
            ddsSetFrequencyHz(g_ddsHz);
            break;
        case FluxArtifact::TESLA_VEDIC_TELLEGEN:
            ulfGateStop();
            digitalWrite(PIN_HBRIDGE_EN, LOW);
            ddsSetFrequencyHz(1200);
            break;
        case FluxArtifact::RESONANT_BRIDGE:
            ulfGateStop();
            digitalWrite(PIN_HBRIDGE_EN, HIGH);
            ddsSetFrequencyHz(43200);
            break;
        case FluxArtifact::ZERO_POINT_GPU_DSP:
            ulfGateStop();
            digitalWrite(PIN_HBRIDGE_EN, LOW);
            ddsSetFrequencyHz(32000);
            break;
        default:
            ulfGateStop();
            digitalWrite(PIN_HBRIDGE_EN, LOW);
            break;
    }
}

static void stopAll() {
    g_artifact = FluxArtifact::IDLE;
    g_trackMppt = false;
    applyArtifactOutputs();
}

// ---------------------------------------------------------------------------
// Telemetry + CLI
// ---------------------------------------------------------------------------
static void emitStatus() {
    JsonDocument doc;
    doc["type"] = "apex";
    doc["domain"] = 1;
    doc["artifact"] = artifactName(g_artifact);
    doc["track"] = g_trackMppt;
    doc["freq_hz"] = g_ddsHz;
    doc["ulf_hz"] = ULF_HZ;
    doc["ulf_ticks"] = g_ulfTicks;
    JsonArray ina = doc["ina226"].to<JsonArray>();
    for (int i = 0; i < 3; ++i) {
        JsonObject node = ina.add<JsonObject>();
        node["addr"] = (i == 0) ? INA_ADDR_A : (i == 1) ? INA_ADDR_B : INA_ADDR_C;
        node["bus_v"] = g_inaBusV[i];
        node["ma"] = g_inaMA[i];
        node["ok"] = g_inaOk[i];
    }
    serializeJson(doc, Serial);
    Serial.println();
}

static void handleCliLine(char *line) {
    while (*line == ' ' || *line == '\t') {
        ++line;
    }
    if (*line == '\0') {
        return;
    }

    if (!strcasecmp(line, "STOP")) {
        stopAll();
        Serial.println("{\"ack\":\"STOP\"}");
        return;
    }
    if (!strcasecmp(line, "STATUS")) {
        emitStatus();
        return;
    }
    if (!strcasecmp(line, "TRACK ON")) {
        g_trackMppt = true;
        Serial.println("{\"ack\":\"TRACK_ON\"}");
        return;
    }
    if (!strcasecmp(line, "TRACK OFF")) {
        g_trackMppt = false;
        Serial.println("{\"ack\":\"TRACK_OFF\"}");
        return;
    }

    if (!strncasecmp(line, "FREQ ", 5)) {
        g_ddsHz = static_cast<uint32_t>(strtoul(line + 5, nullptr, 10));
        if (g_artifact != FluxArtifact::IDLE) {
            ddsSetFrequencyHz(g_ddsHz);
        }
        Serial.printf("{\"ack\":\"FREQ\",\"hz\":%lu}\n", static_cast<unsigned long>(g_ddsHz));
        return;
    }

    if (!strncasecmp(line, "ART ", 4)) {
        char *mode = line + 4;
        if (!strcasecmp(mode, "TELLEGEN")) {
            g_artifact = FluxArtifact::TESLA_VEDIC_TELLEGEN;
        } else if (!strcasecmp(mode, "ULF")) {
            g_artifact = FluxArtifact::PSYCHOTRONIC_ULF;
        } else if (!strcasecmp(mode, "RES")) {
            g_artifact = FluxArtifact::RESONANT_BRIDGE;
        } else if (!strcasecmp(mode, "ZPGPU")) {
            g_artifact = FluxArtifact::ZERO_POINT_GPU_DSP;
        } else {
            Serial.println("{\"ack\":\"ART_UNKNOWN\"}");
            return;
        }
        applyArtifactOutputs();
        Serial.printf("{\"ack\":\"ART\",\"mode\":\"%s\"}\n", artifactName(g_artifact));
        return;
    }

    Serial.println("{\"ack\":\"UNKNOWN\"}");
}

static void cliTask(void *param) {
    (void)param;
    static char buf[160];
    size_t len = 0;
    const TickType_t period = pdMS_TO_TICKS(10);
    TickType_t last = xTaskGetTickCount();
    for (;;) {
        while (Serial.available()) {
            const char c = static_cast<char>(Serial.read());
            if (c == '\n' || c == '\r') {
                if (len > 0) {
                    buf[len] = '\0';
                    if (g_stateMux && xSemaphoreTake(g_stateMux, pdMS_TO_TICKS(50)) == pdTRUE) {
                        handleCliLine(buf);
                        xSemaphoreGive(g_stateMux);
                    }
                    len = 0;
                }
            } else if (len + 1 < sizeof(buf)) {
                buf[len++] = c;
            }
        }
        vTaskDelayUntil(&last, period);
    }
}

static void telemetryTask(void *param) {
    (void)param;
    const TickType_t period = pdMS_TO_TICKS(500);
    TickType_t last = xTaskGetTickCount();
    for (;;) {
        if (g_stateMux && xSemaphoreTake(g_stateMux, pdMS_TO_TICKS(50)) == pdTRUE) {
            emitStatus();
            xSemaphoreGive(g_stateMux);
        }
        vTaskDelayUntil(&last, period);
    }
}

static void measurementTask(void *param) {
    (void)param;
    const uint8_t addrs[3] = {INA_ADDR_A, INA_ADDR_B, INA_ADDR_C};
    float fluxRing[DCT_N] = {0};
    size_t ringIdx = 0;
    const TickType_t period = pdMS_TO_TICKS(20);
    TickType_t last = xTaskGetTickCount();

    for (;;) {
        float sumV = 0.0f;
        for (int i = 0; i < 3; ++i) {
            float v = 0.0f;
            float ma = 0.0f;
            g_inaOk[i] = inaSample(addrs[i], v, ma);
            g_inaBusV[i] = v;
            g_inaMA[i] = ma;
            sumV += v;
        }

        fluxRing[ringIdx % DCT_N] = sumV / 3.0f;
        ++ringIdx;

        if (g_artifact == FluxArtifact::ZERO_POINT_GPU_DSP && ringIdx >= DCT_N) {
            float denoised[DCT_N];
            float ordered[DCT_N];
            for (size_t i = 0; i < DCT_N; ++i) {
                ordered[i] = fluxRing[(ringIdx - DCT_N + i) % DCT_N];
            }
            zpgpuIstaOnce(ordered, denoised);
            (void)denoised;  // available for future telemetry field
        }

        // Simple fractional-OC MPPT shim when tracking harvester bus A
        if (g_trackMppt && g_inaOk[0]) {
            static float vPrev = 0.0f;
            static float pPrev = 0.0f;
            const float v = g_inaBusV[0];
            const float p = v * fabsf(g_inaMA[0]);
            if (vPrev > 0.01f) {
                if (p > pPrev && v > vPrev) {
                    g_ddsHz += 5;
                } else if (p < pPrev) {
                    g_ddsHz = (g_ddsHz > 5) ? g_ddsHz - 5 : 1;
                }
                if (g_artifact == FluxArtifact::TESLA_VEDIC_TELLEGEN) {
                    ddsSetFrequencyHz(g_ddsHz);
                }
            }
            vPrev = v;
            pPrev = p;
        }

        vTaskDelayUntil(&last, period);
    }
}

// ---------------------------------------------------------------------------
// Arduino setup / loop
// ---------------------------------------------------------------------------
void setup() {
    Serial.begin(115200);
    pinMode(PIN_DDS_FSYNC, OUTPUT);
    pinMode(PIN_HBRIDGE_EN, OUTPUT);
    pinMode(PIN_ULF_GATE, OUTPUT);
    digitalWrite(PIN_HBRIDGE_EN, LOW);
    digitalWrite(PIN_ULF_GATE, LOW);

    Wire1.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);

    spiDds.begin(PIN_DDS_SCK, -1, PIN_DDS_MOSI, PIN_DDS_FSYNC);
    ddsSetFrequencyHz(1000);

    g_inaOk[0] = inaInit(INA_ADDR_A);
    g_inaOk[1] = inaInit(INA_ADDR_B);
    g_inaOk[2] = inaInit(INA_ADDR_C);

    Serial2.begin(115200, SERIAL_8N1, PIN_ADC_RX, PIN_ADC_TX);

    g_stateMux = xSemaphoreCreateMutex();

    xTaskCreatePinnedToCore(cliTask, "cli", 4096, nullptr, 2, nullptr, 0);
    xTaskCreatePinnedToCore(telemetryTask, "telem", 4096, nullptr, 1, nullptr, 0);
    xTaskCreatePinnedToCore(measurementTask, "meas", 8192, nullptr, 3, &g_measTask, 1);

    Serial.println("{\"boot\":\"ufw_apex_domain1\",\"version\":\"2.0.0\"}");
}

void loop() {
    vTaskDelay(pdMS_TO_TICKS(1000));
}
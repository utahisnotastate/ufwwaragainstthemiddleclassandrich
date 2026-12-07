/**
 * UFW Apex Golden Master — Domain 3 RP2350 (Pico 2)
 * Core1: MCP4922 stochastic-resonance DAC via repeating_timer
 * Core0: PIO (or software) jitter TRNG, Von Neumann, Page CUSUM, Psi-Lamp LEDs
 *
 * USB-CDC CLI: SIGMA/SWEEP/STOP/BIAS/RESET
 * Telemetry JSON types: "SR", "TRNG"
 */
#include <Arduino.h>
#include <math.h>
#include <pico/multicore.h>
#include <pico/stdlib.h>
#include <stdio.h>
#include <string.h>

#if __has_include("hardware/pio.h")
#include "hardware/pio.h"
#include "hardware/clocks.h"
#define UFW_HAS_PIO 1
#else
#define UFW_HAS_PIO 0
#endif

namespace {

// --- MCP4922 (SPI0) ---
constexpr uint8_t PIN_MCP_CS = 17;
constexpr uint8_t PIN_MCP_SCK = 18;
constexpr uint8_t PIN_MCP_MOSI = 19;
constexpr uint8_t PIN_MCP_LDAC = 20;

// Psi-Lamp RGB (active-high)
constexpr uint8_t PIN_LED_R = 12;
constexpr uint8_t PIN_LED_G = 13;
constexpr uint8_t PIN_LED_B = 14;

constexpr uint32_t SR_TIMER_HZ = 4000;

volatile float g_sigma = 0.35f;
volatile uint16_t g_bias = 2048;
volatile bool g_sweep = false;
volatile bool g_sr_active = true;

struct repeating_timer g_sr_timer;
volatile uint32_t g_sr_ticks = 0;
volatile uint16_t g_last_dac = 0;

// TRNG / CUSUM
volatile uint32_t g_raw_bits = 0;
volatile uint32_t g_vn_bits = 0;
volatile float g_cusum = 0.0f;
constexpr float CUSUM_H = 4.0f;
constexpr float CUSUM_K = 0.05f;

#if UFW_HAS_PIO
constexpr uint PIO_TRNG_SM = 0;
constexpr uint PIO_TRNG_PIN = 6;
static bool g_pio_ok = false;
#endif

static bool g_use_pio_trng = false;

uint32_t software_jitter_sample() {
    uint32_t t0 = micros();
    volatile uint32_t acc = t0;
    for (volatile int i = 0; i < 8 + (int)(t0 & 7); ++i) {
        acc ^= (acc << 5) ^ (acc >> 3) ^ (uint32_t)i;
    }
    uint32_t t1 = micros();
    return acc ^ (t1 << 1) ^ (t0 >> 2);
}

uint32_t read_entropy_word() {
#if UFW_HAS_PIO
    if (g_use_pio_trng) {
        return pio_sm_get_blocking(pio0, PIO_TRNG_SM);
    }
#endif
    return software_jitter_sample();
}

void mcp4922_write(uint16_t value12) {
    value12 &= 0x0FFF;
    uint16_t word = 0x3000 | value12; // channel A, buffered, gain 1x
    digitalWrite(PIN_MCP_CS, LOW);
    shiftOut(PIN_MCP_MOSI, PIN_MCP_SCK, MSBFIRST, (word >> 8) & 0xFF);
    shiftOut(PIN_MCP_MOSI, PIN_MCP_SCK, MSBFIRST, word & 0xFF);
    digitalWrite(PIN_MCP_CS, HIGH);
    digitalWrite(PIN_MCP_LDAC, LOW);
    digitalWrite(PIN_MCP_LDAC, HIGH);
    g_last_dac = value12;
}

bool sr_timer_cb(repeating_timer_t* /*rt*/) {
    if (!g_sr_active) {
        return true;
    }
    static uint32_t phase = 0;
    phase++;
    float signal = sinf((float)phase * 0.05f);
    uint32_t ent = read_entropy_word();
    float noise = ((int32_t)(ent & 0xFFFF) - 32768) / 32768.0f;
    float sigma = g_sigma;
    if (g_sweep) {
        sigma = 0.15f + 0.35f * (0.5f + 0.5f * sinf((float)phase * 0.001f));
    }
    float v = (float)g_bias + 800.0f * signal + 400.0f * sigma * noise;
    if (v < 0.0f) v = 0.0f;
    if (v > 4095.0f) v = 4095.0f;
    mcp4922_write((uint16_t)v);
    g_sr_ticks++;
    return true;
}

void setup_pio_trng() {
    g_use_pio_trng = false;
#if UFW_HAS_PIO
    g_pio_ok = false;
    if (pio_sm_is_claimed(pio0, PIO_TRNG_SM)) {
        return;
    }
    pio_sm_claim(pio0, PIO_TRNG_SM);
    pio_gpio_init(pio0, PIO_TRNG_PIN);
    pio_sm_set_consecutive_pindirs(pio0, PIO_TRNG_SM, PIO_TRNG_PIN, 1, true);
    // Jitter via free-running clock divider — fragile; software path is default-safe
    pio_sm_config cfg = pio_get_default_sm_config();
    sm_config_set_clkdiv(&cfg, 1.0f);
    sm_config_set_sideset_pins(&cfg, PIO_TRNG_PIN);
    pio_sm_init(pio0, PIO_TRNG_SM, 0, &cfg);
    pio_sm_set_enabled(pio0, PIO_TRNG_SM, true);
    g_pio_ok = true;
    g_use_pio_trng = false; // prefer software unless bench enables PIO FIFO feed
#else
    g_use_pio_trng = false;
#endif
}

void psi_lamp_update(bool alarm) {
    if (alarm) {
        digitalWrite(PIN_LED_R, HIGH);
        digitalWrite(PIN_LED_G, LOW);
        digitalWrite(PIN_LED_B, LOW);
    } else {
        digitalWrite(PIN_LED_R, LOW);
        digitalWrite(PIN_LED_G, HIGH);
        digitalWrite(PIN_LED_B, (g_sr_ticks & 0x80) ? HIGH : LOW);
    }
}

void emit_sr_json() {
    printf(
        "{\"type\":\"SR\",\"sigma\":%.4f,\"bias\":%u,\"sweep\":%s,\"dac\":%u,\"ticks\":%lu}\n",
        (double)g_sigma, (unsigned)g_bias, g_sweep ? "true" : "false", (unsigned)g_last_dac,
        (unsigned long)g_sr_ticks);
}

void emit_trng_json(bool alarm) {
    printf(
        "{\"type\":\"TRNG\",\"raw\":%lu,\"von_neumann\":%lu,\"cusum\":%.4f,\"alarm\":%s,"
        "\"source\":\"%s\"}\n",
        (unsigned long)g_raw_bits, (unsigned long)g_vn_bits, (double)g_cusum,
        alarm ? "true" : "false", g_use_pio_trng ? "pio" : "software");
}

void von_neumann_step(uint8_t b) {
    static uint8_t prev_valid = 0;
    static uint8_t prev = 0;
    g_raw_bits++;
    if (!prev_valid) {
        prev = b;
        prev_valid = 1;
        return;
    }
    prev_valid = 0;
    if (prev != b) {
        g_vn_bits++;
        float bit_val = (prev == 0 && b == 1) ? 1.0f : 0.0f;
        float mean = (g_vn_bits & 1) ? 0.5f : 0.5f;
        g_cusum = fmaxf(0.0f, g_cusum + (bit_val - mean) - CUSUM_K);
        if (g_cusum > CUSUM_H) {
            g_cusum = 0.0f;
        }
    }
}

void handle_cli(const char* line) {
    if (strncmp(line, "SIGMA", 5) == 0) {
        float s = 0.35f;
        sscanf(line + 5, "%f", &s);
        if (s < 0.0f) s = 0.0f;
        if (s > 2.0f) s = 2.0f;
        g_sigma = s;
        printf("OK SIGMA %.4f\n", (double)g_sigma);
        return;
    }
    if (strncmp(line, "BIAS", 4) == 0) {
        int b = 2048;
        sscanf(line + 4, "%d", &b);
        if (b < 0) b = 0;
        if (b > 4095) b = 4095;
        g_bias = (uint16_t)b;
        printf("OK BIAS %u\n", (unsigned)g_bias);
        return;
    }
    if (strncmp(line, "SWEEP", 5) == 0) {
        g_sweep = true;
        g_sr_active = true;
        printf("OK SWEEP\n");
        return;
    }
    if (strncmp(line, "STOP", 4) == 0) {
        g_sweep = false;
        g_sr_active = false;
        printf("OK STOP\n");
        return;
    }
    if (strncmp(line, "RESET", 5) == 0) {
        g_cusum = 0.0f;
        g_raw_bits = 0;
        g_vn_bits = 0;
        g_sr_ticks = 0;
        g_sweep = false;
        g_sr_active = true;
        printf("OK RESET\n");
        return;
    }
    printf("ERR unknown:%s\n", line);
}

void core1_entry() {
    pinMode(PIN_MCP_CS, OUTPUT);
    pinMode(PIN_MCP_LDAC, OUTPUT);
    pinMode(PIN_MCP_MOSI, OUTPUT);
    pinMode(PIN_MCP_SCK, OUTPUT);
    digitalWrite(PIN_MCP_CS, HIGH);
    digitalWrite(PIN_MCP_LDAC, HIGH);

    if (!add_repeating_timer_us(-1000000 / SR_TIMER_HZ, sr_timer_cb, nullptr, &g_sr_timer)) {
        printf("ERR sr_timer\n");
    }

    while (true) {
        tight_loop_contents();
    }
}

}  // namespace

void setup() {
    stdio_init_all();
    Serial.begin(115200);
    pinMode(PIN_LED_R, OUTPUT);
    pinMode(PIN_LED_G, OUTPUT);
    pinMode(PIN_LED_B, OUTPUT);
    setup_pio_trng();

    printf("{\"type\":\"BOOT\",\"domain\":3,\"fw\":\"rp2350_domain3_crystal_sr\"}\n");

    multicore_launch_core1(core1_entry);

    uint32_t next_sr_ms = 0;
    uint32_t next_trng_ms = 0;
    bool cusum_alarm = false;

    while (true) {
        uint32_t now = millis();

        if (now >= next_trng_ms) {
            uint32_t w = read_entropy_word();
            for (int i = 0; i < 16; ++i) {
                von_neumann_step((w >> i) & 1);
            }
            cusum_alarm = g_cusum >= (CUSUM_H * 0.85f);
            psi_lamp_update(cusum_alarm);
            emit_trng_json(cusum_alarm);
            next_trng_ms = now + 250;
        }

        if (now >= next_sr_ms) {
            emit_sr_json();
            next_sr_ms = now + 500;
        }

        if (Serial.available()) {
            static char buf[96];
            size_t n = Serial.readBytesUntil('\n', buf, sizeof(buf) - 1);
            buf[n] = '\0';
            // trim CR
            if (n > 0 && buf[n - 1] == '\r') {
                buf[n - 1] = '\0';
            }
            handle_cli(buf);
        }
    }
}

void loop() {
    // Arduino main is unused — superloop in setup()
}
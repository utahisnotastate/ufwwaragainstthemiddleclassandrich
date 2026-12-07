#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <esp_timer.h>
#include <cmath>
#include <cstring>

#ifndef NODE_ID
#define NODE_ID 0
#endif

static constexpr int   NUM_NODES       = 4;
static constexpr int   STATE_DIM       = 4;
static constexpr int   GOSSIP_MS       = 100;  // 10 Hz C4 ring gossip tick
static constexpr int   EPOCH_ROUNDS    = 25;   // 2.5 s/epoch (exact Cramér-Rao convergence)
static constexpr float PRIOR_J0        = 0.05f;
static constexpr float PACER_PERIOD_S  = 10.0f; // 0.10 Hz HRV resonance breathing cycle

// Replace with each physical board's WiFi.macAddress() printed on boot
static const uint8_t RING_MACS[NUM_NODES][6] = {
    {0x34, 0x85, 0x18, 0xAA, 0x00, 0x01}, // Node 0 (CoreS3 Anchor)
    {0x34, 0x85, 0x18, 0xAA, 0x00, 0x02}, // Node 1 (AtomS3 Lite)
    {0x34, 0x85, 0x18, 0xAA, 0x00, 0x03}, // Node 2 (AtomS3 Lite)
    {0x34, 0x85, 0x18, 0xAA, 0x00, 0x04}, // Node 3 (AtomS3 Lite)
};

// Orthogonal rank-1 observation vectors h_m (each isolated node is algebraically blind)
static const float H_VEC[NUM_NODES][STATE_DIM] = {
    { 0.50f,  0.50f,  0.50f,  0.50f},
    { 0.50f, -0.50f,  0.50f, -0.50f},
    { 0.50f,  0.50f, -0.50f, -0.50f},
    { 0.50f, -0.50f, -0.50f,  0.50f},
};
static const float NODE_SIGMA[NUM_NODES] = {0.08f, 0.10f, 0.09f, 0.11f};

struct __attribute__((packed)) FisherPacket {
    uint8_t  magic;
    uint8_t  sender_id;
    uint32_t epoch_id;
    uint32_t round_id;
    float    J[STATE_DIM * STATE_DIM];
    float    eta[STATE_DIM];
};

static QueueHandle_t  g_rx_q       = nullptr;
static volatile bool  g_pacer_on   = true;
static volatile float g_local_meas = 0.0f;

static bool solve4x4(const float A_in[16], const float b_in[4], float x_out[4]) {
    double M[4][5];
    for (int r = 0; r < 4; ++r) {
        for (int c = 0; c < 4; ++c) M[r][c] = static_cast<double>(A_in[r * 4 + c]);
        M[r][4] = static_cast<double>(b_in[r]);
    }
    for (int col = 0; col < 4; ++col) {
        int piv = col;
        double mv = std::fabs(M[col][col]);
        for (int r = col + 1; r < 4; ++r) {
            if (std::fabs(M[r][col]) > mv) { mv = std::fabs(M[r][col]); piv = r; }
        }
        if (mv < 1e-12) return false;
        if (piv != col) for (int c = col; c < 5; ++c) std::swap(M[col][c], M[piv][c]);
        double d = M[col][col];
        for (int c = col; c < 5; ++c) M[col][c] /= d;
        for (int r = 0; r < 4; ++r) {
            if (r == col) continue;
            double f = M[r][col];
            for (int c = col; c < 5; ++c) M[r][c] -= f * M[col][c];
        }
    }
    for (int r = 0; r < 4; ++r) x_out[r] = static_cast<float>(M[r][4]);
    return true;
}

static void onEspNowRecv(const uint8_t *mac, const uint8_t *data, int len) {
    (void)mac;
    if (len != static_cast<int>(sizeof(FisherPacket))) return;
    FisherPacket pkt;
    std::memcpy(&pkt, data, sizeof(pkt));
    if (pkt.magic != 0x23 || pkt.sender_id >= NUM_NODES) return;
    BaseType_t woken = pdFALSE;
    xQueueSendFromISR(g_rx_q, &pkt, &woken);
    if (woken) portYIELD_FROM_ISR();
}

static void initRank1Obs(float y_val, float J_out[16], float eta_out[4]) {
    float inv_v = 1.0f / (NODE_SIGMA[NODE_ID] * NODE_SIGMA[NODE_ID]);
    const float *h = H_VEC[NODE_ID];
    for (int r = 0; r < STATE_DIM; ++r) {
        eta_out[r] = inv_v * h[r] * y_val;
        for (int c = 0; c < STATE_DIM; ++c) J_out[r * STATE_DIM + c] = inv_v * h[r] * h[c];
    }
}

// ===================== CORE 1: C4 METROPOLIS-HASTINGS FISHER GOSSIP =====================
static void taskFisherMesh(void *pvParams) {
    (void)pvParams;
    const int left  = (NODE_ID + NUM_NODES - 1) % NUM_NODES;
    const int right = (NODE_ID + 1) % NUM_NODES;

    float J_cur[16] = {}, eta_cur[4] = {};
    float J_nbr[2][16] = {}, eta_nbr[2][4] = {};
    bool  has_nbr[2] = {false, false};
    uint32_t epoch = 0, round = 0;

    // Seed local rank-1 reading from internal chip temperature sensor + hardware jitter
    g_local_meas = temperatureRead() - 35.0f;
    initRank1Obs(g_local_meas, J_cur, eta_cur);

    TickType_t last_wake = xTaskGetTickCount();
    for (;;) {
        FisherPacket rx;
        while (xQueueReceive(g_rx_q, &rx, 0) == pdTRUE) {
            if (rx.sender_id == left) {
                std::memcpy(J_nbr[0], rx.J, 64);
                std::memcpy(eta_nbr[0], rx.eta, 16);
                has_nbr[0] = true;
            } else if (rx.sender_id == right) {
                std::memcpy(J_nbr[1], rx.J, 64);
                std::memcpy(eta_nbr[1], rx.eta, 16);
                has_nbr[1] = true;
            }
        }

        FisherPacket tx = { 0x23, NODE_ID, epoch, round, {}, {} };
        std::memcpy(tx.J, J_cur, 64);
        std::memcpy(tx.eta, eta_cur, 16);
        esp_now_send(RING_MACS[left],  reinterpret_cast<const uint8_t *>(&tx), sizeof(tx));
        esp_now_send(RING_MACS[right], reinterpret_cast<const uint8_t *>(&tx), sizeof(tx));

        float wl = has_nbr[0] ? 0.25f : 0.0f;
        float wr = has_nbr[1] ? 0.25f : 0.0f;
        float ws = 1.0f - wl - wr;
        for (int i = 0; i < 16; ++i) J_cur[i] = ws * J_cur[i] + wl * J_nbr[0][i] + wr * J_nbr[1][i];
        for (int i = 0; i < 4; ++i)  eta_cur[i] = ws * eta_cur[i] + wl * eta_nbr[0][i] + wr * eta_nbr[1][i];
        has_nbr[0] = has_nbr[1] = false;

        if (++round >= EPOCH_ROUNDS) {
            float J_post[16], eta_post[4], x_hat[4] = {};
            for (int r = 0; r < 4; ++r) {
                eta_post[r] = static_cast<float>(NUM_NODES) * eta_cur[r];
                for (int c = 0; c < 4; ++c) {
                    J_post[r * 4 + c] = static_cast<float>(NUM_NODES) * J_cur[r * 4 + c]
                                      + ((r == c) ? PRIOR_J0 : 0.0f);
                }
            }
            bool ok = solve4x4(J_post, eta_post, x_hat);
            float trJ = J_cur[0] + J_cur[5] + J_cur[10] + J_cur[15];
            Serial.printf(
                "{\"type\":\"mesh\",\"node\":%d,\"epoch\":%lu,\"ok\":%s,\"trJ\":%.3f,"
                "\"y\":%.3f,\"x_hat\":[%.3f,%.3f,%.3f,%.3f]}\n",
                NODE_ID, static_cast<unsigned long>(epoch), ok ? "true" : "false",
                trJ, g_local_meas, x_hat[0], x_hat[1], x_hat[2], x_hat[3]
            );
            g_local_meas = temperatureRead() - 35.0f;
            initRank1Obs(g_local_meas, J_cur, eta_cur);
            epoch++; round = 0;
        }
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(GOSSIP_MS));
    }
}

// ===================== CORE 0: 0.10 HZ EMPATHY PACER & CLI =====================
static void taskEmpathyPacerAndCli(void *pvParams) {
    (void)pvParams;
    TickType_t last_wake = xTaskGetTickCount();
    String cmd;
    uint32_t tick = 0;

    for (;;) {
        while (Serial.available() > 0) {
            char c = static_cast<char>(Serial.read());
            if (c == '\n' || c == '\r') {
                cmd.trim(); cmd.toUpperCase();
                if (cmd == "PACER ON")       g_pacer_on = true;
                else if (cmd == "PACER OFF") g_pacer_on = false;
                cmd = "";
            } else if (cmd.length() < 32) cmd += c;
        }
        if (g_pacer_on && (++tick % 20U == 0U)) {
            double t_s = static_cast<double>(esp_timer_get_time()) * 1e-6;
            double ph  = fmod(t_s, static_cast<double>(PACER_PERIOD_S)) / static_cast<double>(PACER_PERIOD_S);
            float  amp = 0.5f * (1.0f - cosf(2.0f * static_cast<float>(M_PI) * static_cast<float>(ph)));
            Serial.printf("{\"type\":\"pacer\",\"node\":%d,\"phase\":%.2f,\"amp\":%.3f,\"cue\":\"%s\"}\n",
                          NODE_ID, ph, amp, (ph < 0.45) ? "INHALE" : "EXHALE");
        }
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(50));
    }
}

void setup() {
    Serial.begin(921600);
    WiFi.mode(WIFI_STA);
    WiFi.disconnect();
    esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);
    Serial.printf("{\"boot\":\"UFW-APEX-D5-MESH\",\"node\":%d,\"mac\":\"%s\"}\n",
                  NODE_ID, WiFi.macAddress().c_str());

    g_rx_q = xQueueCreate(16, sizeof(FisherPacket));
    if (esp_now_init() == ESP_OK) {
        esp_now_register_recv_cb(onEspNowRecv);
        const int nbrs[2] = {(NODE_ID + NUM_NODES - 1) % NUM_NODES, (NODE_ID + 1) % NUM_NODES};
        for (int p : nbrs) {
            esp_now_peer_info_t peer = {};
            std::memcpy(peer.peer_addr, RING_MACS[p], 6);
            peer.channel = 1;
            peer.encrypt = false;
            esp_now_add_peer(&peer);
        }
    }
    xTaskCreatePinnedToCore(taskFisherMesh,         "fisher_mesh", 4096, nullptr, 2, nullptr, 1);
    xTaskCreatePinnedToCore(taskEmpathyPacerAndCli, "pacer_cli",   4096, nullptr, 1, nullptr, 0);
}

void loop() { vTaskDelete(nullptr); }

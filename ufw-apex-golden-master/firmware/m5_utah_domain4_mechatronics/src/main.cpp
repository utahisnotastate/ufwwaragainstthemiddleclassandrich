#include <Arduino.h>
#include <Wire.h>
#include <M5Unified.h>
#include <esp_timer.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <freertos/queue.h>
#include <math.h>

// ===================== PINOUT & I2C ADDRESSES (CORES3) =====================
static constexpr int      PIN_I2C1_SDA     = 2;
static constexpr int      PIN_I2C1_SCL     = 1;
static constexpr uint8_t  ADDR_AS5600      = 0x36;
static constexpr uint8_t  ADDR_INA226      = 0x40;

static constexpr int      PIN_SERVO_PITCH  = 5;  // LEDC Ch0: 50 Hz (1000-2000 us)
static constexpr int      PIN_SERVO_ROLL   = 6;  // LEDC Ch1: 50 Hz (1000-2000 us)
static constexpr int      PIN_DRV_IN1      = 7;  // LEDC Ch2: 20 kHz Ultrasonic PWM
static constexpr int      PIN_DRV_IN2      = 8;  // LEDC Ch3: 20 kHz Ultrasonic PWM

static constexpr int      CH_PITCH         = 0;
static constexpr int      CH_ROLL          = 1;
static constexpr int      CH_MOT_IN1       = 2;
static constexpr int      CH_MOT_IN2       = 3;

static constexpr float    DT_CTRL_S        = 0.005f; // Exact 200 Hz control loop
static constexpr float    I_STALL_LIMIT_A  = 2.20f;  // Software gearbox/motor protection
static constexpr float    KT_MOTOR_NM_A    = 0.18f;  // Shaft torque constant (N*m/A)
static constexpr float    CYCLOID_RATIO    = 10.0f;  // 10:1 cycloidal reduction stage
static constexpr float    CYCLOID_EFF      = 0.80f;

enum class MechMode : uint8_t { IDLE = 0, GIMBAL = 1, TORQUE_POS = 2 };

struct MechFrame {
    uint64_t ts_us;
    uint8_t  mode;
    float    pitch_deg;
    float    roll_deg;
    float    gyro_x_dps;
    float    enc_deg;
    float    target_deg;
    float    motor_i_a;
    float    torque_nm;
    float    pwm_cmd;
    uint8_t  fault; // Bit0: Overcurrent Stall Trip | Bit1: I2C Err
};

static QueueHandle_t     g_tel_q       = nullptr;
static volatile MechMode g_mode        = MechMode::GIMBAL;
static volatile float    g_target_deg  = 180.0f;
static volatile float    g_kp          = 2.20f;
static volatile float    g_ki          = 0.15f;
static volatile float    g_kd          = 0.08f;
static volatile bool     g_fault_latch = false;

// ===================== EXTERNAL WIRE1 SENSORS (AS5600 & INA226) =====================
static bool readAs5600Deg(float &out_deg) {
    Wire1.beginTransmission(ADDR_AS5600);
    Wire1.write(0x0C); // RAW_ANGLE MSB
    if (Wire1.endTransmission(false) != 0) return false;
    if (Wire1.requestFrom(static_cast<int>(ADDR_AS5600), 2, true) != 2) return false;
    uint16_t raw = ((static_cast<uint16_t>(Wire1.read()) & 0x0FU) << 8) | Wire1.read();
    out_deg = static_cast<float>(raw) * (360.0f / 4096.0f);
    return true;
}

static bool readIna226Amps(float &out_amps) {
    Wire1.beginTransmission(ADDR_INA226);
    Wire1.write(0x01); // Shunt Voltage (2.5 uV / LSB across 0.1 Ohm)
    if (Wire1.endTransmission(false) != 0) return false;
    if (Wire1.requestFrom(static_cast<int>(ADDR_INA226), 2, true) != 2) return false;
    int16_t raw = static_cast<int16_t>((Wire1.read() << 8) | Wire1.read());
    out_amps = (static_cast<float>(raw) * 2.5e-6f) / 0.100f;
    return true;
}

// ===================== ACTUATOR DRIVERS (50 HZ SERVO & 20 KHZ DRV8871) =====================
static void writeServoDeg(int ch, float deg) {
    deg = fmaxf(15.0f, fminf(165.0f, deg)); // Hard mechanical end-stop guard
    float pulse_us = 1000.0f + (deg / 180.0f) * 1000.0f;
    // 14-bit resolution @ 50 Hz (20,000 us period -> 16384 counts)
    uint32_t duty = static_cast<uint32_t>((pulse_us / 20000.0f) * 16384.0f);
    ledcWrite(ch, duty);
}

static void writeDrv8871(float cmd_norm) {
    // cmd_norm in [-1.0, +1.0], 10-bit resolution @ 20 kHz (0..1023)
    cmd_norm = fmaxf(-1.0f, fminf(1.0f, cmd_norm));
    uint32_t mag = static_cast<uint32_t>(fabsf(cmd_norm) * 1023.0f);
    if (mag < 25U) {
        ledcWrite(CH_MOT_IN1, 0);
        ledcWrite(CH_MOT_IN2, 0);
    } else if (cmd_norm > 0.0f) {
        ledcWrite(CH_MOT_IN1, mag);
        ledcWrite(CH_MOT_IN2, 0);
    } else {
        ledcWrite(CH_MOT_IN1, 0);
        ledcWrite(CH_MOT_IN2, mag);
    }
}

// ===================== CORE 1 TASK: 200 HZ DETERMINISTIC CONTROL LOOP =====================
static void taskMechatronics200Hz(void *pvParams) {
    (void)pvParams;
    TickType_t last_wake = xTaskGetTickCount();

    float pitch_est = 0.0f, roll_est = 0.0f;
    float pid_int = 0.0f, prev_err = 0.0f;
    uint32_t tick = 0;

    for (;;) {
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(5)); // Exact 200 Hz
        tick++;

        // 1. Sample CoreS3 Internal BMI270 6-DOF IMU
        float ax = 0, ay = 0, az = 1.0f, gx = 0, gy = 0, gz = 0;
        if (M5.Imu.isEnabled()) {
            M5.Imu.getAccel(&ax, &ay, &az);
            M5.Imu.getGyro(&gx, &gy, &gz);
        }
        float acc_pitch = atan2f(-ax, sqrtf(ay * ay + az * az)) * (180.0f / static_cast<float>(M_PI));
        float acc_roll  = atan2f(ay, az) * (180.0f / static_cast<float>(M_PI));
        // Complementary fusion (98% gyro integration + 2% gravity anchor)
        pitch_est = 0.98f * (pitch_est + gy * DT_CTRL_S) + 0.02f * acc_pitch;
        roll_est  = 0.98f * (roll_est  + gx * DT_CTRL_S) + 0.02f * acc_roll;

        // 2. Sample External AS5600 Encoder & INA226 Torque Current
        float enc_deg = 0.0f, mot_i = 0.0f;
        bool ok_enc = readAs5600Deg(enc_deg);
        bool ok_ina = readIna226Amps(mot_i);

        uint8_t fault = 0;
        if (fabsf(mot_i) > I_STALL_LIMIT_A) {
            g_fault_latch = true;
            writeDrv8871(0.0f);
            fault |= (1U << 0);
        }
        if (g_mode == MechMode::TORQUE_POS && !(ok_enc && ok_ina)) {
            fault |= (1U << 1);
        }

        // 3. Execute Active Control Mode
        float pwm_out = 0.0f;
        if (g_mode == MechMode::GIMBAL) {
            writeDrv8871(0.0f);
            // Counter-rotate servos to hold payload level against base tilt
            writeServoDeg(CH_PITCH, 90.0f - pitch_est);
            writeServoDeg(CH_ROLL,  90.0f - roll_est);
        } else if (g_mode == MechMode::TORQUE_POS && !g_fault_latch && ok_enc) {
            // Shortest wrapped angular error in [-180, +180] deg
            float err = g_target_deg - enc_deg;
            while (err >  180.0f) err -= 360.0f;
            while (err < -180.0f) err += 360.0f;

            pid_int = fmaxf(-50.0f, fminf(50.0f, pid_int + err * DT_CTRL_S));
            float deriv = (err - prev_err) / DT_CTRL_S;
            prev_err = err;

            pwm_out = (g_kp * err + g_ki * pid_int + g_kd * deriv) / 100.0f;
            writeDrv8871(pwm_out);
        } else {
            writeDrv8871(0.0f);
            pid_int = 0.0f;
        }

        // Emit telemetry at 20 Hz (every 10th control tick) or immediately on fault
        if ((tick % 10U == 0U) || (fault != 0)) {
            MechFrame f = {
                static_cast<uint64_t>(esp_timer_get_time()),
                static_cast<uint8_t>(g_mode),
                pitch_est, roll_est, gx, enc_deg, g_target_deg,
                mot_i, fabsf(mot_i) * KT_MOTOR_NM_A * CYCLOID_RATIO * CYCLOID_EFF,
                pwm_out, fault
            };
            if (xQueueSend(g_tel_q, &f, 0) != pdTRUE) {
                MechFrame stale;
                xQueueReceive(g_tel_q, &stale, 0);
                xQueueSend(g_tel_q, &f, 0);
            }
        }
    }
}

// ===================== CORE 0 TASK: NON-BLOCKING CLI & STREAMER =====================
static void taskCli(void *pvParams) {
    (void)pvParams;
    MechFrame f;
    char buf[280];
    String cmd;
    cmd.reserve(48);

    for (;;) {
        while (Serial.available() > 0) {
            char c = static_cast<char>(Serial.read());
            if (c == '\n' || c == '\r') {
                cmd.trim(); cmd.toUpperCase();
                if (cmd == "STOP" || cmd == "MODE IDLE") { g_mode = MechMode::IDLE; }
                else if (cmd == "MODE GIMBAL")           { g_mode = MechMode::GIMBAL; }
                else if (cmd == "MODE TORQUE")           { g_fault_latch = false; g_mode = MechMode::TORQUE_POS; }
                else if (cmd.startsWith("TARGET ")) {
                    float t = cmd.substring(7).toFloat();
                    if (t >= 0.0f && t <= 360.0f) g_target_deg = t;
                }
                cmd = "";
            } else if (cmd.length() < 44) cmd += c;
        }

        if (xQueueReceive(g_tel_q, &f, pdMS_TO_TICKS(25)) == pdTRUE) {
            int n = snprintf(
                buf, sizeof(buf),
                "{\"ts_us\":%llu,\"mode\":%u,\"pitch\":%.2f,\"roll\":%.2f,\"gx\":%.2f,"
                "\"enc\":%.2f,\"tgt\":%.1f,\"i_a\":%.3f,\"tau_nm\":%.3f,\"pwm\":%.3f,\"fault\":%u}\n",
                static_cast<unsigned long long>(f.ts_us), static_cast<unsigned int>(f.mode),
                f.pitch_deg, f.roll_deg, f.gyro_x_dps, f.enc_deg, f.target_deg,
                f.motor_i_a, f.torque_nm, f.pwm_cmd, static_cast<unsigned int>(f.fault)
            );
            if (n > 0 && Serial.availableForWrite() >= n) {
                Serial.write(reinterpret_cast<const uint8_t *>(buf), static_cast<size_t>(n));
            }
        }
    }
}

void setup() {
    auto cfg = M5.config();
    cfg.internal_imu = true;
    M5.begin(cfg);
    M5.Power.setExtOutput(true);

    Serial.begin(115200);
    Wire1.begin(PIN_I2C1_SDA, PIN_I2C1_SCL, 400000);
    Wire1.setTimeOut(4);

    // 50 Hz 14-bit Servo LEDC channels + 20 kHz 10-bit Ultrasonic Motor PWM channels
    ledcSetup(CH_PITCH, 50, 14);      ledcAttachPin(PIN_SERVO_PITCH, CH_PITCH);
    ledcSetup(CH_ROLL,  50, 14);      ledcAttachPin(PIN_SERVO_ROLL,  CH_ROLL);
    ledcSetup(CH_MOT_IN1, 20000, 10); ledcAttachPin(PIN_DRV_IN1, CH_MOT_IN1);
    ledcSetup(CH_MOT_IN2, 20000, 10); ledcAttachPin(PIN_DRV_IN2, CH_MOT_IN2);
    writeDrv8871(0.0f);
    writeServoDeg(CH_PITCH, 90.0f);
    writeServoDeg(CH_ROLL,  90.0f);

    g_tel_q = xQueueCreate(16, sizeof(MechFrame));
    Serial.println("{\"boot\":\"UFW-APEX-D4\",\"cmds\":[\"MODE GIMBAL\",\"MODE TORQUE\",\"TARGET <0-360>\",\"STOP\"]}");

    xTaskCreatePinnedToCore(taskMechatronics200Hz, "mech_200hz", 6144, nullptr, 3, nullptr, 1);
    xTaskCreatePinnedToCore(taskCli, "mech_cli", 4096, nullptr, 1, nullptr, 0);
}

void loop() { vTaskDelete(nullptr); }

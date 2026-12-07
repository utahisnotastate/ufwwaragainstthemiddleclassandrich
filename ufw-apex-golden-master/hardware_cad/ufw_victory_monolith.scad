// =============================================================================
// THE UFW VICTORY MONOLITH & CYCLOIDAL ACTUATOR ROTOR (Parametric OpenSCAD)
// Stackable 3-Tier Shielded Bench Tower for M5Stack CoreS3 + Domains 1-4 PCBs
// Features: 12.7 mm Copper-Foil EMI Channels, M3 Heat-Set Bosses, N52 Hatch
// =============================================================================
$fn = 48;
render_part = "all"; // "all", "bay", "top_bezel", "cycloid_rotor"

// -------- Monolith Stackable Bay Parameters (mm) --------
bay_w       = 72.0;  // Accommodates 54.6 mm CoreS3 or 65 mm EIT/VNA PCB + walls
bay_l       = 72.0;
bay_h       = 28.0;
wall        = 2.6;
floor_t     = 2.4;
foil_w      = 13.0;  // 12.7 mm 3M 1181 conductive copper tape channel
foil_d      = 0.65;
m3_ins_d    = 4.6;   // M3x4 mm heat-set brass insert
mag_d       = 6.2;   // 6x2 mm N52 disc magnets
corner_r    = 4.0;

// -------- 10:1 Cycloidal Rotor Parameters (mm) --------
cyc_R       = 24.0;  // Pin-ring pitch radius
cyc_e       = 1.2;   // Eccentricity
cyc_Rr      = 2.4;   // Roller pin radius
cyc_N       = 11;    // Number of ring pins -> Reduction Ratio = N - 1 = 10:1
cyc_h       = 8.0;

module rbox(w, l, h, r) {
    hull() {
        for (x = [r, w - r], y = [r, l - r])
            translate([x, y, 0]) cylinder(r = r, h = h);
    }
}

module monolith_stack_bay() {
    difference() {
        rbox(bay_w, bay_l, bay_h, corner_r);

        // Interior electronics/motor cavity
        translate([wall, wall, floor_t])
            rbox(bay_w - 2 * wall, bay_l - 2 * wall, bay_h, 2.0);

        // Recessed Copper-Foil Faraday Channel on floor & side walls
        translate([(bay_w - foil_w) / 2, wall + 1.0, floor_t - foil_d])
            cube([foil_w, bay_l - 2 * wall - 2.0, foil_d + 0.1]);
        translate([wall - foil_d, wall + 4.0, floor_t + 3.0])
            cube([foil_d + 0.1, bay_l - 2 * wall - 8.0, foil_w]);
        translate([bay_w - wall - 0.1, wall + 4.0, floor_t + 3.0])
            cube([foil_d + 0.1, bay_l - 2 * wall - 8.0, foil_w]);

        // Rear Cable / Bus Pass-Through Slot (USB-C & 18 AWG Power)
        translate([bay_w / 2 - 9.0, bay_l - wall - 1.0, floor_t + 4.0])
            cube([18.0, wall + 2.0, 12.0]);

        // Vertical Inter-Tier Ribbon Bus Slot in Floor
        translate([bay_w / 2 - 10.0, bay_l - wall - 8.0, -0.5])
            cube([20.0, 5.0, floor_t + 1.0]);

        // Bottom alignment sockets for stacking onto lower bay
        for (x = [7.5, bay_w - 7.5], y = [7.5, bay_l - 7.5])
            translate([x, y, -0.1]) cylinder(d = 6.2, h = 2.2);
    }

    // Four Corner M3 Heat-Set Standoff Columns (Top Rim Alignment)
    for (x = [7.5, bay_w - 7.5], y = [7.5, bay_l - 7.5]) {
        difference() {
            translate([x, y, floor_t]) cylinder(d = 8.4, h = bay_h - floor_t);
            translate([x, y, bay_h - 6.0]) cylinder(d = m3_ins_d, h = 6.5);
        }
    }
}

module monolith_cores3_bezel() {
    difference() {
        rbox(bay_w, bay_l, 8.0, corner_r);
        // M5Stack CoreS3 Flush Display Window (54.6 x 54.6 mm)
        translate([(bay_w - 54.6) / 2, (bay_l - 54.6) / 2, -0.5])
            cube([54.6, 54.6, 9.0]);
        // 4x M3 Clearance Counterbores + 4x N52 Magnet Pockets
        for (x = [7.5, bay_w - 7.5], y = [7.5, bay_l - 7.5]) {
            translate([x, y, -0.5]) cylinder(d = 3.4, h = 9.0);
            translate([x, y, 5.5])  cylinder(d = 6.2, h = 3.0);
        }
    }
}

module cycloidal_disk_10to1() {
    steps = 180;
    pts = [
        for (i = [0 : steps - 1])
            let(
                t   = i * 360 / steps,
                psi = atan2(sin((1 - cyc_N) * t), (cyc_R / (cyc_e * cyc_N)) - cos((1 - cyc_N) * t)),
                x   = (cyc_R * cos(t)) - (cyc_Rr * cos(t + psi)) - (cyc_e * cos(cyc_N * t)),
                y   = (-cyc_R * sin(t)) + (cyc_Rr * sin(t + psi)) + (cyc_e * sin(cyc_N * t))
            ) [x, y]
    ];
    difference() {
        linear_extrude(height = cyc_h) polygon(points = pts);
        // Central eccentric bearing bore (608ZZ 22 mm or 6802 15 mm scaled to 12 mm)
        translate([0, 0, -0.5]) cylinder(d = 12.2, h = cyc_h + 1.0);
        // 6x Output Drive Pin Holes on R = 12 mm pitch circle
        for (k = [0 : 5]) {
            ang = k * 60;
            translate([12.0 * cos(ang), 12.0 * sin(ang), -0.5])
                cylinder(d = 5.6, h = cyc_h + 1.0);
        }
    }
}

if (render_part == "bay") monolith_stack_bay();
else if (render_part == "top_bezel") monolith_cores3_bezel();
else if (render_part == "cycloid_rotor") cycloidal_disk_10to1();
else {
    monolith_stack_bay();
    translate([bay_w + 10, 0, 0]) monolith_cores3_bezel();
    translate([bay_w / 2, bay_l + 32, 0]) cycloidal_disk_10to1();
}

// The printed parts that try the cue lever's pull on the turntable: stand, crank, rod, clip and the clip's ring.
// Drawn by trial.py, which gives the sizes from linkage.json. Frame: the arm's pivot on the plinth's top, x right, y back, z up; mm.
part = "scene"; folder = "";                // folder: what export.py wrote
foot = [0, 0, 0]; up = [0, 0, 1]; travel_deg = 0; crank_y = 0; crank_r = 1; reach = 0; slot = 0;    // from linkage.json
catch_peg = [0, 0];                         // linkage.peg(0): the peg's y and z, the lever on its catch
end_y = 0; down = 0; peg_now = [0, 0];      // where the rod's front end is, and the lever: 0 on its catch, 1 lying
arm_deg = 0;
bore = 2.6;                                 // measured: the lever's slim part, 2026-12-30
d_bore = 3.1;                               // chosen: on a shaft of 3 (maker)
$fn = 48;

// ---- the motor's stand, for two; only the front bay is used ----
edge = 8; right_x = 67.6; back_y = 90.3;    // chosen: the stand from the plinth's right edge; the plinth, measured
base = [25, 36, 1.2]; sx = right_x - edge - base.x; sy = back_y - base.y;
axis = base.z + 2.7 + 7.5;                  // a rubber of 2.9 measured, pressed a little, and half the motor
bays = [crank_y, crank_y + 18]; wires = [-1, 1];            // the side each motor's wires leave by
shaft_x = sx + 2;
module motor(s) rotate([0, 90, 0]) {        // maker's drawing: shaft 3 x 10, collar 4 x 0.7, gears 9 long, can 15 x 11; 12.0 x 9.9 measured
  translate([-4.95, -6, 0]) cube([9.9, 12, 9]);
  translate([0, 0, 9]) cylinder(d = 15, h = 11);
  translate([0, 0, 20]) cylinder(d = 6, h = 1);
  translate([0, 0, -10]) cylinder(d = 3, h = 10.1);
  translate([0, 0, -.7]) cylinder(d = 4, h = .8);
  translate([-5.8, s > 0 ? 6.5 : -10.7, 9]) cube([11.6, 4.2, 11]);      // the green board and its solder: 18.0 over all measured, the width off a photo
}
module stand() difference() {
  union() {
    translate([sx, sy, 0]) cube(base);
    for (y = bays) translate([sx + 2.2, y - 9, 0]) cube([19.6, y > crank_y ? 17 : 18, axis + 1]);
  }
  for (i = [0, 1]) translate([shaft_x, bays[i], 0]) {
    translate([0, -6.2, axis - 5.1]) cube([9.1, 12.4, 30]);
    translate([9, 0, axis]) rotate([0, 90, 0]) cylinder(d = 15.3, h = 11.5);
    translate([9, -7.65, axis]) cube([11.5, 15.3, 30]);
    translate([9.2, -4.2, base.z]) cube([11, 8.4, 9]);
    translate([7.5, wires[i] > 0 ? 6.2 : -14.2, base.z]) cube([13, 8, 30]);
  }
}
module fixed_motor() {
  translate([shaft_x, crank_y, axis]) motor(wires[0]);
  translate([shaft_x + 9.5, crank_y - 4, base.z]) cube([10, 8, 2.69]);     // the rubber under it
}

// ---- the crank and the rod ----
neck = 3; gap = .3; hook = 6;               // chosen: the crank's pin, the play round it, the hook's width on it, against swinging
side = end_y + reach - crank_y; lean = asin(side / crank_r);
pin = [crank_y + side, axis - crank_r * cos(lean)];
crank_x = shaft_x - 4.9;
module crank_flat() {
  difference() {
    hull() { cylinder(d = 7.5, h = 4); translate([crank_r, 0, 0]) cylinder(d = 4, h = 4); }
    translate([0, 0, -1]) difference() { cylinder(d = d_bore, h = 9); translate([d_bore / 2 - .5, -5, -1]) cube([9, 10, 20]); }
  }
  translate([crank_r, 0, 0]) mirror([0, 0, 1]) {
    translate([0, 0, -.1]) cylinder(d = neck, h = hook + .5);
    translate([0, 0, hook + .3]) cylinder(d1 = neck, d2 = 4.6, h = .8);
    translate([0, 0, hook + 1.1]) cylinder(d = 4.6, h = .8);
  }
}
module crank() translate([crank_x, crank_y, axis]) rotate([lean, 0, 0]) rotate([0, 90, 0]) crank_flat();

strip = 3; peg_d = 3; window = peg_d + 2 * gap + .3;        // chosen: the rod's thickness, the clip's peg, the window's height round it
rod_x = [crank_x - .1 - strip, crank_x - .1];               // 2 mm outside the right foot of the arm's base
sensor = [20.4, .7, 18.2, 25.6];            // the counterweight sensor's board, x y and size: 29 from the right edge, 64.0 from the back, measured 2027-01-02
beside = sensor[0] + sensor[2] + 2.4;       // the rod's inner face as it goes round the sensor
under = -2.9;                               // the rod's flat underside, its bed when printed: 0.5 above the wood at the crank's lowest
length = reach + .35;                       // from the pin to the peg, pulled: the rod slopes, so a little over the reach
module rod() {                              // y along it from the crank's pin; printed as it lies
  ends = [-length - peg_d / 2, -length + slot + peg_d / 2]; out = beside - rod_x[0];
  back = -29.5;                             // ahead of the crank when pulled, behind the sensor when parked
  path = [[0, ends[1] + .5], [0, ends[1] + 2], [out, ends[1] + 2 + out], [out, back], [0, back + out], [0, -2]];
  difference() {
    union() {
      for (i = [0 : 4]) hull() for (p = [path[i], path[i + 1]]) translate([rod_x[0] + p.x, p.y - .5, under]) cube([strip, 1, strip]);
      translate([rod_x[0], ends[0] - 1.9, under]) cube([strip, ends[1] - ends[0] + 3.8, window / 2 + 1.6 - under]);
      translate([rod_x[1] - hook, -3.1, under]) cube([hook, 6.2, -under]);
      translate([rod_x[1] - hook, 0, 0]) rotate([0, 90, 0]) cylinder(d = 6.2, h = hook);
    }
    translate([0, ends[0], -window / 2]) cube([60, ends[1] - ends[0], window]);
    translate([20, 0, 0]) rotate([0, 90, 0]) cylinder(d = neck + gap, h = 20);
    translate([20, -1.4, -9]) cube([20, 2.8, 9]);           // it snaps on the pin from above
  }
}
module rod_at() translate([0, pin.x, pin.y]) rotate([-atan2(peg_now.y - pin.y, pin.x - peg_now.x), 0, 0]) rod();

// ---- the clip, its peg and its ring: drawn with the lever along y and the printer's bed under the peg ----
u = up / norm(up); ex = [1, 0, 0]; wv = (ex - u.x * u) / norm(ex - u.x * u);
peg0 = [foot.x, catch_peg.x, catch_peg.y]; off = peg0 - foot;
n0 = cross(wv, u); nv = off * n0 > 0 ? -n0 : n0;
bed = off * nv - peg_d / 2 + .15;           // the peg flattened 0.15 on the bed
ring_part = [5.6, 9.6]; body_to = 17; widths = [5.5, 6.5];  // along the lever; the ring's part widens, and closes the mouth as the ring goes on
head_deg = 45;                              // the head lies across the window in use; the rod goes on with its rear lifted this much
module on_lever() multmatrix([[wv.x, u.x, nv.x, foot.x], [wv.y, u.y, nv.y, foot.y], [wv.z, u.z, nv.z, foot.z]]) children();
module off_lever() multmatrix([[wv.x, wv.y, wv.z, 0], [u.x, u.y, u.z, 0], [nv.x, nv.y, nv.z, 0]]) translate(-foot) children();
module bar(a, b, d) {
  v = peg0 + [a - foot.x, 0, 0] - foot;
  translate([v * wv, v * u, v * nv]) rotate([0, 0, atan2(ex * u, ex * wv)]) rotate([0, 90, 0]) cylinder(d = d, h = b - a);
}
module slice(d, y, low = 0) translate([0, y, 0]) { rotate([-90, 0, 0]) cylinder(d = d, h = .01); translate([-d / 2, 0, bed - low]) cube([d, .01, .1]); }
module clip() intersection() {
  difference() {
    union() {
      hull() { slice(widths[0], ring_part[0]); slice(widths[1], ring_part[1]); }
      hull() { slice(widths[1], ring_part[1]); slice(widths[1], body_to); }
      bar(19.6, rod_x[1] + 2.5, peg_d);
      intersection() {
        bar(rod_x[1] + .5, rod_x[1] + 2.5, 20);
        off_lever() translate([0, peg0.y, peg0.z]) rotate([head_deg, 0, 0])
          hull() for (t = [-1.6, 1.6]) translate([25, t, 0]) rotate([0, 90, 0]) cylinder(d = 3.2, h = 15);
      }
    }
    rotate([-90, 0, 0]) cylinder(d = bore, h = 30);
    translate([-1.1, 0, 0]) cube([2.2, 30, 9]);
  }
  translate([-30, -10, bed]) cube([80, 60, 30]);
}
ring_l = ring_part[1] - ring_part[0];
ring_slack = .15;                           // chosen, each side: how far it goes on, so how hard it holds; to be printed in several
module ring() difference() {                // goes over the lever's handle first, and waits by the foot until the clip is on
  hull() for (y = [0, ring_l]) slice(widths[1] + 3, y, 1.5);
  hull() { slice(widths[0] + 2 * ring_slack, -.01, .25); slice(widths[1] + 2 * ring_slack, ring_l + .01, .25); }
}
module ring_on() translate([0, ring_part[0] + .1, 0]) ring();

// ---- the turntable, and what may not meet ----
module rega(n) import(str(folder, "/", n, ".stl"));
module lever_at() translate([0, foot.y, foot.z]) rotate([travel_deg * down, 0, 0]) translate([0, -foot.y, -foot.z]) children();
module sensor_board() { translate([sensor[0], sensor[1], 0]) cube([sensor[2], sensor[3], 5.6]); translate([25, 26, 0]) cube([9, 6, 6]); }
module arm_now() rotate(arm_deg) for (n = ["arm", "weight", "stub"]) rega(n);
module still() { for (n = ["base", "cue_top", "cue_bar", "plinth"]) rega(n); stand(); fixed_motor(); sensor_board(); }
module clipped() lever_at() on_lever() { clip(); ring_on(); }

if (part == "stand") translate([-sx, -sy, 0]) stand();
else if (part == "crank") translate([0, 0, 4]) rotate([180, 0, 0]) crank_flat();
else if (part == "rod") translate([0, 0, -under]) rod();
else if (part == "clip") translate([0, 0, -bed]) clip();
else if (part == "ring") rotate([90, 0, 0]) ring();
else if (part == "rod_still") intersection() { rod_at(); union() { still(); crank(); lever_at() rega("lever"); } }
else if (part == "rod_clip") intersection() { rod_at(); clipped(); }
else if (part == "crank_still") intersection() { crank(); union() { for (n = ["base", "plinth"]) rega(n); stand(); } }
else if (part == "clip_still") intersection() { clipped(); still(); }
else if (part == "arm_all") intersection() { arm_now(); union() { rod_at(); clipped(); crank(); } }
else {
  color("#8a6a52") rega("plinth"); color("#4a4a4a") for (n = ["base", "cue_top", "cue_bar"]) rega(n); color("#18a058") sensor_board();
  color("#e9edf0") lever_at() rega("lever"); color("#3f7fd0") rod_at(); color("#2e9e4f") crank(); color("#9fb4c4") fixed_motor(); color("#e8a33d") stand();
  lever_at() on_lever() { color("#e02020") clip(); color("#f5c518") ring_on(); }
}

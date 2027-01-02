// The Rega P2's add-ons, with the turntable as a stand-in. export.py makes the page's model from it.
// Origin: the arm's pivot on the plinth's top. x to the right, y to the back, z up; mm. The arm is on its rest.
// The figures shared with linkage.py come from linkage.json, through export.py. "measured" and "photo": docs/plan.md, "Sizes".
part = "all";
$fn = 64;

// ---- the turntable ----
right = 67.6; back = 90.3;        // measured; derived: the back lobe's end is 62.3 from the edge, measured, and 28 from the pivot
axis_z = 0; weight_d = 0; weight_y = [0, 0]; stub = 0; lever_foot = [0, 0, 0]; lever_up = [0, 0, 1]; peg_r = 0; peg_lag = 0;      // export.py: the counterweight, measured; the cue lever's foot (photo), its tip from there, measured, and the clip's peg
pillar_d = 34; pillar_h = 25;     // measured; photo
lid_side = 3.5; lid_back = 3.8;   // measured: the lid's walls; they stand inside the plinth's edges, flush outside
lid_h = 66;                       // photo

// ---- the add-ons ----
low = 8;                          // chosen: leaves room for the fork under the counterweight, 17 up when lifted by hand
wall = 1.4;
pcb_t = 1; under_pico = 3;         // maker: the Pico's board; chosen: room under it for its parts (2.8 the tallest, its USB socket) and the wires
bar_t = 1.5;                      // chosen: the two bars that hold the Pico up
high = 27.5;                      // derived: a driver's board standing, 24.1, on 1.4 of room for the platter sensor's wires, 0.6 of play, and the wall
gap = 2;                          // chosen: between the shell and the arm's base, whose outline is known within about 0.8
wire_d = 1.5;                     // chosen: black steel wire
plate_z = 0; plate_t = 2.9;      // export.py; derived: the fork, over the pull and the foot's lobes, 2 mm under the lifted weight
crank_y = 0; crank_z = 0; crank_r = 0; crank_pin_x = 0; pull_x = 0; pin_r = 0; pins = []; sleeve_d = 0; rim_r = 0; teeth = 1; pinion_teeth = 1; fork_deg = [0, 0, 0]; plate_r = [0, 1]; tip_r = [0, 1]; ear_r = 0; post_deg = 0; pad_r = 0; pads_deg = []; rest_gap = 0; tab_gap = 0; tab_r = 0; tab_x = [0, 0]; lip_r = 0; lip_deg = [0, 0];      // export.py
pinion_r = rim_r * pinion_teeth / teeth;      // derived: both gears have the same pitch
rest_z = plate_z - rest_gap;      // derived: where the fork lies, a hair under it so that the solids do not touch
boss_z = 20;                      // chosen: 7 mm of plastic hold each pin
guide_r = 0; pinion_z = 7.9;      // guide_r, the fork's groove: export.py; chosen: the pinion's axis
sensor_right = 29; sensor_back = 64;              // measured on the turntable, 2027-01-02: the counterweight sensor's board from the plinth's right and back edges
sensor_size = [18.2, 25.8];                       // the board; its chip is in the middle (the owner's photos)
eye = [right - sensor_right - sensor_size.x / 2, back - sensor_back - sensor_size.y / 2];      // derived: the chip, and the window over it

module at_edge(r) { offset(r) offset(-r) children(); }

// ---- stand-ins ----
module plinth() translate([right - 447, back - 360, -30]) linear_extrude(30) at_edge(1.5) square([447, 360]);
module feet() for (p = [[-355, -235], [12, -235], [-355, 50], [12, 50]]) translate([p.x, p.y, -45]) cylinder(d = 40, h = 15);
module shelf() translate([-460, -330, -53]) cube([600, 490, 8]);
module glass() translate([-201.6, -93, 14]) cylinder(d = 300, h = 12, $fn = 180);
module mat() translate([-201.6, -93, 26]) cylinder(d = 296, h = 3, $fn = 180);
module record() translate([-201.6, -93, 29]) difference() { cylinder(d = 301, h = 1.6, $fn = 180); for (r = [64, 82, 99, 117, 134]) translate([0, 0, 1.2]) difference() { cylinder(r = r + .5, h = 1, $fn = 180); translate([0, 0, -1]) cylinder(r = r - .3, h = 3, $fn = 180); } }
module label() translate([-201.6, -93, 30.2]) cylinder(d = 100, h = .7, $fn = 120);
module spindle() { translate([-201.6, -93, 26]) cylinder(d = 7, h = 16); translate([-201.6, -93, 0]) cylinder(d = 124, h = 14); }

module base() {                                     // the arm's own base: pillar, three-lobed foot, bias board, rest
  cylinder(d = pillar_d, h = pillar_h - 1); translate([0, 0, pillar_h - 1]) cylinder(d1 = pillar_d, d2 = pillar_d - 2, h = 1);
  union() { linear_extrude(9) foot(); linear_extrude(11) offset(-2) foot(); }
  hull() { translate([-4, -8, 20]) cylinder(r = 7, h = 6); translate([-4, -64, 21]) cylinder(r = 5, h = 5); }
  translate([-9, -70, 21]) cube([11, 6, 15]);
  translate([0, -67, axis_z]) rotate([90, 0, 0]) difference() { cylinder(r = 8, h = 6, center = true); cylinder(r = 5.9, h = 8, center = true); translate([-12, 3, -5]) cube([10, 10, 10]); }
  translate([-19, -28, 9]) cylinder(d = 14, h = 15);
}
module foot() offset(-13) offset(13) union() { circle(pillar_d / 2); for (a = [90, -30, -150]) rotate(a) translate([15, 0]) at_edge(1) translate([0, -5.2]) square([13, 10.4]); }   // its three lobes: fitted to close photos of the third template
module cue_top() translate([0, -1.3, 0]) { translate([-19, -28, 24]) cylinder(d = 11.5, h = 1); translate([-19, -28, 24]) cylinder(d = 3, h = 6); }
module cue_bar() intersection() { translate([0, 0, 30]) rotate_extrude() translate([33, 0]) square([4.5, 3.5]); linear_extrude(60) polygon([[-12, -60], [-60, -60], [-60, 3], [-12, 3]]); }

module arm() {
  hull() { translate([0, 0, 33]) cylinder(r = 13, h = 15); translate([0, 0, 29]) cylinder(r = 12, h = 5); }
  for (s = [-1, 1]) rotate(s * 12) hull() { translate([s * 14, 0, 41]) rotate([0, 90, 0]) cylinder(d = 22, h = 5, center = true); translate([s * 23, 0, 40]) rotate([0, 90, 0]) cylinder(d = 17, h = 3, center = true); translate([s * 17, -8, 29]) cube([4, 16, 3]); }
  translate([0, 0, axis_z]) rotate([90, 0, 0]) { cylinder(r1 = 11, r2 = 7, h = 24); translate([0, 0, 24]) cylinder(r1 = 7, r2 = 5.4, h = 46); translate([0, 0, 70]) cylinder(r1 = 5.4, r2 = 4.6, h = 146); }
  translate([0, 0, axis_z]) rotate([-90, 0, 0]) { cylinder(r1 = 11, r2 = 7.5, h = 19); cylinder(r = 5.5, h = 24); }
  hull() { translate([-3, -212, 38.5]) cube([6, 1, 5]); translate([0, -240, 38.5]) rotate(-20) translate([-9, -9, 0]) cube([18, 22, 3]); }
  hull() { translate([8, -240, 40]) sphere(1.3); translate([19, -252, 47]) sphere(.9); }
}
module weight() translate([0, weight_y[0], axis_z]) rotate([-90, 0, 0]) let (t = weight_y[1] - weight_y[0]) { cylinder(d1 = weight_d - 2, d2 = weight_d, h = 1); translate([0, 0, 1]) cylinder(d = weight_d, h = t - 2); translate([0, 0, t - 1]) cylinder(d1 = weight_d, d2 = weight_d - 2, h = 1); }
module stub() translate([0, weight_y[1], axis_z]) rotate([-90, 0, 0]) { cylinder(r = 5.4, h = stub); for (i = [1, 4, 7]) translate([0, 0, i]) cylinder(r = 6, h = 1.8); }
module cartridge() rotate(0) translate([0, -238, 0]) rotate(-20) hull() { translate([-7, -8, 37]) cube([14, 18, 1.5]); translate([-3, -10, 31.2]) cube([6, 12, 1]); }
module lever() {                                    // the grooved silver rod, up on its catch: leaning out and back
  translate(lever_foot) sphere(2.4);
  p = lever_foot; d = lever_up;
  function on(t) = p + d * t;
  hull() { translate(on(0)) sphere(1); translate(on(.55)) sphere(1.2); }
  hull() { translate(on(.55)) sphere(1.6); translate(on(1)) sphere(2.2); }
  for (t = [.66, .73, .8]) hull() { translate(on(t)) sphere(2.6); translate(on(t + .015)) sphere(2.6); }
}

// ---- the add-ons ----
module clip() {                                     // on the slim part of the lever: a split ring, and a peg for the pull
  p = lever_foot; d = lever_up; c = p + d * .36; a = -atan2(d.y, d.z) - peg_lag;
  peg = [c.x, p.y - peg_r * sin(a), p.z + peg_r * cos(a)];
  hull() { translate(c - d * .04) sphere(2); translate(c + d * .04) sphere(2); }
  hull() { translate(c) sphere(1.2); translate(peg) sphere(1.1); }
  translate(peg) rotate([0, 90, 0]) cylinder(d = 1.5, h = 25.6 - c.x);
}

// p: the angle of its end, parked; its top; its foot's angle and radius. Pin B's foot stands outside the cue lever's tip, and its end comes in over it.
module at_pin(p) translate([pin_r * sin(p[0]), pin_r * cos(p[0]), 0]) children();
module at_foot(p) translate([p[3] * sin(p[2]), p[3] * cos(p[2]), 0]) children();
module finger(p, d, from) let (z = p[1] - sleeve_d / 2, a = [pin_r * sin(p[0]), pin_r * cos(p[0])], b = [p[3] * sin(p[2]), p[3] * cos(p[2])], n = max(norm(b - a), .001)) hull() for (q = [a, a + (b - a) * min(1, from / n)]) translate([q.x, q.y, z]) sphere(d = d);
function bent(p) = p[3] != pin_r;
module pie(r1, r2, a1, a2) difference() { intersection() { circle(r2, $fn = 200); polygon(concat([[0, 0]], [for (i = [0:24]) let (a = a1 + (a2 - a1) * i / 24) 99 * [sin(a), cos(a)]])); } circle(r1, $fn = 200); }
module arc(r, w, a1, a2) { pie(r - w / 2, r + w / 2, a1, a2); for (a = [a1, a2]) translate(r * [sin(a), cos(a)]) circle(w / 2); }
module fork() {
  difference() {
    translate([0, 0, plate_z]) linear_extrude(plate_t) at_edge(1.2) union() { pie(plate_r[0], plate_r[1], fork_deg[0], fork_deg[1]); pie(tip_r[0], tip_r[1], 60, fork_deg[2]); for (p = pins) at_foot(p) circle(ear_r); }
    translate([0, 0, plate_z - .1]) linear_extrude(1.9) arc(guide_r, 3.4, fork_deg[0] + 2.7, fork_deg[1] - 2.7);      // the groove it runs in, from below
    for (i = [-17:20]) rotate(-i * 360 / teeth) translate([-.6, rim_r - 1.9, plate_z - .1]) cube([1.2, 6, 1.1]);      // teeth on its underside: their pitch and extent are right, their shape is for show
  }
  for (p = pins) { at_foot(p) translate([0, 0, plate_z + 1]) { cylinder(d = wire_d, h = p[1] - plate_z - (bent(p) ? 2.5 : 3)); cylinder(d = 4, h = boss_z - plate_z - 1); } if (bent(p)) finger(p, wire_d, 99); }
}
module sleeves() for (p = pins) if (bent(p)) finger(p, sleeve_d, 4); else at_pin(p) { translate([0, 0, p[1] - 10.5]) cylinder(d = sleeve_d, h = 10.5 - sleeve_d / 2); translate([0, 0, p[1] - sleeve_d / 2]) sphere(d = sleeve_d); }
// Two posts whose tips run in the fork's groove, and six pads: on them it lies level wherever it turns. The shell's two tabs keep the pinion from lifting it.
module tabs() for (s = [0, 1]) mirror([s, 0, 0]) translate([0, 0, plate_z + plate_t + tab_gap]) linear_extrude(1.6) difference() { translate([tab_x[0], 40]) square([tab_x[1] - tab_x[0], 14.5]); circle(tab_r, $fn = 200); }
// The keeper: a thin wall inside the arc, on the shell, held by two pegs. Its lips over the fork's inner edge keep a pushing pin from tipping it.
eye_size = [7, 8];                // chosen: wider than the chip, 4 x 2
keeper_r = [30.4, 32.2];          // derived: past the gap round the arm's base, and 0.8 short of the fork
peg_at = [29.8, 39];              // chosen: radius and angle, under the thicker ends
module pegs(d, h) for (s = [-1, 1]) translate(peg_at[0] * [s * sin(peg_at[1]), cos(peg_at[1]), 0]) translate([0, 0, low - h]) cylinder(d = d, h = h + .01);
module keeper() translate([0, 0, .03]) {      // a hair up, so that the solids do not touch
  lip = plate_z + plate_t + tab_gap;
  translate([0, 0, low]) linear_extrude(lip + 1 - low) pie(keeper_r[0], keeper_r[1], -lip_deg[1], lip_deg[1]);
  for (s = [0, 1]) mirror([s, 0, 0]) {
    translate([0, 0, low]) linear_extrude(3.5) at_edge(.8) pie(28, keeper_r[1], lip_deg[0], lip_deg[1] + 1);
    translate([0, 0, lip]) linear_extrude(1) pie(keeper_r[1] - .5, lip_r, lip_deg[0], lip_deg[1]);
    translate([0, 0, lip + .6]) linear_extrude(.4) pie(keeper_r[1] - .5, lip_r, lip_deg[0] - 4, lip_deg[1]);      // higher where the fork's end comes in under it
  }
  pegs(2.6, 3.8);
}
module guides() {
  for (a = [-post_deg, post_deg]) translate(guide_r * [sin(a), cos(a), 0]) { translate([0, 0, low - .5]) cylinder(d = 6, h = rest_z - low + .5); translate([0, 0, low - .5]) cylinder(d = 3, h = plate_z - low + 2); }
  for (a = pads_deg) translate([pad_r * sin(a), pad_r * cos(a), low - .5]) cylinder(d = 4, h = rest_z - low + .5);
}
module saddles() for (y = [9, 29]) translate([pull_x - 2, y - .8, low - .5]) difference() { cube([4, 1.6, 3.7]); translate([1.2, -1, 2.4]) cube([1.6, 4, 9]); }      // the pull lies in them
// The shell: a low arc under the fork, and a block across the back for the motors.
module lowpart() difference() { union() { at_edge(3) pie(0, 50, -48, 94); pie(38, 45, -87, -40); } circle(pillar_d / 2 + gap); offset(gap) foot(); translate([-60, -60]) square([120, 58]); }
block = [-32.5, 53, 92.5, 30.2];  // x, y and size; derived: the drivers standing beside the arm's motor; chosen: 4 mm to the lid's side wall. 3.3 are left to its back one, where screws stand out
module backpart() at_edge(4) translate([block.x, block.y]) square([block.z, block[3]]);
module outline() difference() { at_edge(1) union() { lowpart(); intersection() { translate([-15, 38]) square([75, 30]); pie(0, 80, -16, 47); } backpart(); } circle(pillar_d / 2 + gap); offset(gap) foot(); }
module shell() difference() {
  union() { tabs(); saddles(); linear_extrude(low) outline(); for (l = [[0, 0], [1, .4], [1.6, 1.2]]) linear_extrude(high - 1.6 + l[0]) offset(-l[1]) backpart(); }
  difference() { translate([0, 0, -.01]) linear_extrude(low - wall) offset(-wall) outline(); pegs(5.4, 4.4); }
  difference() { translate([0, 0, -.01]) linear_extrude(high - wall) offset(-wall) backpart(); pico_end(); }
  translate([-5.2, rim_r - 5.5, 3]) cube([10.4, 13.5, 20]);                                         // the pinion's opening
  hull() for (p = [[53.7, 3], [53.7, 10.6], [36, 10.6]]) translate([crank_pin_x, p.x, p.y]) rotate([-90, 0, 0]) cylinder(d = 3.4, h = 1);      // the pull
  translate([eye.x - sensor_size.x / 2 - .3, eye.y - sensor_size.y / 2 - .3, -.01]) cube([sensor_size.x + .6, sensor_size.y + .6, 3.6]);      // its board comes near the wall beside the arm's foot
  translate([cable_x - .5, block.y + block[3] - 2, 1.2]) cube([4, 3, 2.6]);                       // the power cable, out over the plinth's back edge
  translate([block.x - 1, 69, -.01]) cube([3, 6, 1.6]);                                             // the platter sensor's four wires
  pegs(2.7, 4.5);
  translate([eye.x, eye.y, 0]) linear_extrude(40) at_edge(1) square(eye_size, center = true);     // the sensor's window
}
module skirt() linear_extrude(1.2) difference() { offset(-1.6) outline(); translate([-5.5, 62]) square([11, 15]); translate([block.x, 69]) square([28, 6]); }      // the floor, open under the motor and for the platter sensor's wires
module window() translate([eye.x, eye.y, low - 1]) linear_extrude(.8) at_edge(1) square(eye_size, center = true);
module geared_stepper() {                                                              // GM15BY-VSM1527-100-10D (maker's drawing), its shaft down
  translate([6.5, -5.8, 9]) cube([4.2, 11.6, 11]);                                     // its green board and the solder: 18.0 over all measured, the width off a photo
  translate([-6, -5, 0]) cube([12, 10, 9]); translate([0, 0, 9]) cylinder(d = 15, h = 11); translate([0, 0, 20]) cylinder(d = 6, h = 1);
  translate([0, 0, -10]) cylinder(d = 3, h = 10);
}
module carry_stepper() translate([0, rim_r + 8.5, pinion_z]) rotate([-90, 0, 0]) geared_stepper();
module pinion() translate([0, rim_r - 1.5, pinion_z]) rotate([-90, 0, 0]) difference() { union() { cylinder(r = pinion_r - .7, h = 4); for (i = [1:pinion_teeth]) rotate(i * 360 / pinion_teeth) translate([-.5, 0, 0]) cube([1, pinion_r + .4, 4]); } translate([0, 0, -1]) cylinder(d = 5, h = 9); }      // its bore: room for a round hub on the D-shaped shaft, and the silicone
module lift_stepper() translate([33, crank_y, crank_z]) rotate([0, 90, 0]) rotate(90) geared_stepper();
module home_switches() for (p = [[9, 57], [21, 73]]) translate([p.x, p.y, 4]) cube([8, 4, 7]);      // tell the program where the fork and the crank stand
module lift_crank() translate([29.8, crank_y, crank_z]) rotate([0, 90, 0]) difference() { union() { cylinder(d = 7, h = 1.8); hull() { cylinder(d = 5, h = 1.8); translate([crank_r, 0, 0]) cylinder(d = 1.5, h = 1.8); } } translate([0, 0, -1]) cylinder(d = 3.1, h = 4); }
module sensor() translate([eye.x, eye.y, 1.6]) { translate([-sensor_size.x / 2, -sensor_size.y / 2, 0]) cube([sensor_size.x, sensor_size.y, 1.6]); translate([-2, -2.5, 1.6]) cube([4, 5, 1.1]); translate([-3.5, 8.6, 1.6]) cube([7, 4.3, 2.9]); }
// ---- inside the block: the Pico under its top, a driver beside it and one standing, and the wires ----
pico_at = [block.x + block.z - wall - .9 - 51, 56.8, high - wall - .3 - pcb_t];      // its antenna's end, over the gap between the motors
module pico() translate(pico_at) { cube([51, 21, pcb_t]); for (p = [[10, 5, 12, 11, 2.5], [30, 7, 7, 7, 1], [45.4, 6.5, 6.4, 8, 2.8]]) translate([p[0], p[1], -p[4]]) cube([p[2], p[3], p[4]]); }      // maker; the heights of its parts read off photos
module pico_end() for (y = [.3, 14.7]) translate([pico_at.x + 48.1, pico_at.y + y, pico_at.z - under_pico - bar_t]) cube([9, 6, under_pico + bar_t - .05]);      // part of the shell: the Pico's USB end lies on it, its socket between
module pico_bar() translate([pico_at.x + 1, 0, pico_at.z - under_pico]) {             // clicks in under the other end; its feet touch the board by its holes only
  translate([0, block.y + wall + .1, -bar_t]) cube([4, block[3] - 2 * wall - .2, bar_t]);
  for (y = [3.2, 14.8]) translate([0, pico_at.y + y, 0]) cube([3, 3, under_pico - .05]);
}
module drivers() for (x = [2.9, 13.3]) translate([block.x + x, 54.75, 1.4]) {      // two Adafruit 6353, standing: the board, its terminals, its capacitor, and the room for the wires soldered along its foot (maker; the heights read off photos)
  cube([1.6, 26.7, 24.1]); translate([1.6, 5.3, 16.6]) cube([8.4, 15.9, 7]); translate([1.6, 23, 14]) rotate([0, 90, 0]) cylinder(d = 6.3, h = 7); translate([1.6, 2, 2]) cube([2.5, 22, 13]);
}
module wiring() {                 // the room kept for the wires: over the arm's motor, down between the two motors, and to the counterweight sensor
  translate([-8, 59, 15.9]) cube([15.4, 14, 5.6]); translate([7.3, 59, 15.9]) cube([5, 14, 4.2]); translate([12, 62, 2]) cube([4.2, 11, 19.5]);      // lower under the Pico's bar
  for (p = [[[13, 62], [22, 48]], [[22, 48], [eye.x, 28.3]]]) hull() for (q = p) translate([q.x, q.y, 2]) cylinder(d = 3.5, h = 1.2);
}
cable_x = -8;                     // chosen: between the drivers and the lid's hinge holder
module cable() translate([cable_x, 0, 0]) {      // the USB cable's last piece, soldered to the Pico, and the socket it ends in under the plinth
  translate([0, 77, 1.4]) cube([3, back - 76, 1.5]); translate([0, back, -33]) cube([3, 1.5, 35.9]); translate([0, 84, -33]) cube([3, back - 82.5, 1.5]);
  translate([-4.5, 66, -35.5]) cube([12, 18, 5.4]);
}
module platter_wires() for (i = [0:3]) translate([0, 1.2 * i, 0]) { hull() for (p = [[cable_x - 2, 70.2], [-140, 70.2]]) translate([p.x, p.y, .6]) sphere(d = 1, $fn = 12); hull() for (p = [[-140, 70.2], [-158, 36.8]]) translate([p.x, p.y, .6]) sphere(d = 1, $fn = 12); }
module hinge() translate([right - 71, back, -14]) cube([70, 5, 14]);                          // the lid's holder (photo)
module lid() {                                      // closed; its screws' places are read off a photo; they stand out 1 mm (the owner, 2027-01-02)
  difference() { translate([right - 447, back - 360, .1]) cube([447, 360, lid_h]); translate([right - 447 + lid_side, back - 360 + lid_side, -1]) cube([447 - 2 * lid_side, 360 - lid_side - lid_back, lid_h - 2.5]); }
  for (x = [25.7, 49.8]) translate([right - x, back - lid_back + .1, 7.8]) rotate([90, 0, 0]) cylinder(d = 6, h = 1.1);
}
module platter_cradle() translate([-171.5, 38.6, 0]) difference() { linear_extrude(3.5) at_edge(3) square([30, 22], center = true); translate([0, 0, 1]) linear_extrude(5) square([25.8, 18.2], center = true); }
module platter_sensor() translate([-171.5, 38.6, 1]) { translate([-12.9, -9.1, 0]) cube([25.8, 18.2, 1.6]); translate([-2, -2.5, 1.6]) cube([4, 5, 2.4]); }

if (part == "plinth") plinth(); else if (part == "hinge") hinge(); else if (part == "lid") lid(); else if (part == "feet") feet(); else if (part == "shelf") shelf();
else if (part == "glass") glass(); else if (part == "mat") mat(); else if (part == "record") record();
else if (part == "label") label(); else if (part == "spindle") spindle(); else if (part == "base") base();
else if (part == "cue_top") cue_top(); else if (part == "cue_bar") cue_bar(); else if (part == "arm") arm();
else if (part == "weight") weight(); else if (part == "stub") stub(); else if (part == "cartridge") cartridge();
else if (part == "lever") lever(); else if (part == "clip") clip(); else if (part == "shell") shell(); else if (part == "floor") skirt();
else if (part == "window") window(); else if (part == "fork") fork(); else if (part == "sleeves") sleeves(); else if (part == "guides") guides(); else if (part == "keeper") keeper(); else if (part == "pinion") pinion();
else if (part == "carry_stepper") carry_stepper(); else if (part == "home_switches") home_switches(); else if (part == "lift_stepper") lift_stepper();
else if (part == "lift_crank") lift_crank(); else if (part == "sensor") sensor();
else if (part == "cable") cable(); else if (part == "platter_cradle") platter_cradle(); else if (part == "platter_sensor") platter_sensor();
else if (part == "pico") pico(); else if (part == "pico_bar") pico_bar(); else if (part == "drivers") drivers(); else if (part == "wiring") wiring(); else if (part == "platter_wires") platter_wires();

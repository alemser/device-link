// The Rega P2's add-ons, with the turntable as a stand-in. export.py makes the page's model from it.
// Origin: the arm's pivot on the plinth's top. x to the right, y to the back, z up; mm. The arm is on its rest.
// The figures shared with linkage.py come from linkage.json. "photo": read off docs/images/2026-12-29-*, within
// about 3 mm, to be measured with a calliper before anything is printed.
part = "all";
$fn = 64;

// ---- the turntable (photo, or Rega's figures) ----
right = 52; back = 87;            // the plinth's edges from the pivot (photo)
pillar_d = 30; pillar_h = 28;     // photo
axis_z = 41;                      // the tube's and the weight's centre (photo)
weight_d = 37.6;                  // retailers' listing
lever_y = -31; lever_z = 10;      // the cue lever's axis, running left to right (photo)

// ---- the add-ons ----
low = 13;                         // chosen: under the counterweight, whose underside is at 22 (photo)
high = 19.5;                      // derived: the lift crank's 7.5 mm round 9.5 mm up, and the shell's wall
wall = 1.4;
gap = 1.5;                        // chosen: between the shell and the arm's base
wire_d = 1.5;                     // chosen: black steel wire
finger_z = 16.5;                  // derived: over the shell, under the weight
post_top = 43;                    // derived: past the weight's middle, its widest
servo = [20.2, 20.2, 8.5];        // a 3.7 g sub-micro servo (seller), on its side
crank_y = 64; crank_z = 9.5;      // linkage.json; the drum turns on the same line
rd = 3.2; ra = 3.2; rb = 2.6; la = 5; lb = 4; xa = 6; xb = 12;      // drum, pulleys, their levels and grooves: export.py
A = [0, 0]; B = [0, 0]; RA = 0; RB = 0; pa = 0; pb = 0;      // the fingers: export.py gives them from linkage.json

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
  hull() { linear_extrude(9) foot(); linear_extrude(12) offset(-2) foot(); }
  hull() { translate([-4, -8, 20]) cylinder(r = 7, h = 6); translate([-4, -64, 21]) cylinder(r = 5, h = 5); }
  translate([-9, -70, 21]) cube([11, 6, 15]);
  translate([0, -67, axis_z]) rotate([90, 0, 0]) difference() { cylinder(r = 8, h = 6, center = true); cylinder(r = 5.9, h = 8, center = true); translate([-12, 3, -5]) cube([10, 10, 10]); }
  translate([-19, -28, 9]) cylinder(d = 14, h = 15);
}
module foot() offset(-4) offset(4) union() { circle(15.5); for (a = [110, -20, -164]) rotate(a) translate([15.5, 0]) circle(6.5); }   // its lobes: photo
module cue_top() { translate([-19, -28, 24]) cylinder(d = 11.5, h = 1); translate([-19, -28, 24]) cylinder(d = 3, h = 6); }
module cue_bar() intersection() { translate([0, 0, 30]) rotate_extrude() translate([33, 0]) square([4.5, 3.5]); linear_extrude(60) polygon([[-12, -60], [-60, -60], [-60, 3], [-12, 3]]); }

module arm() {
  hull() { translate([0, 0, 33]) cylinder(r = 13, h = 15); translate([0, 0, 29]) cylinder(r = 12, h = 5); }
  for (s = [-1, 1]) rotate(s * 12) hull() { translate([s * 14, 0, 41]) rotate([0, 90, 0]) cylinder(d = 22, h = 5, center = true); translate([s * 23, 0, 40]) rotate([0, 90, 0]) cylinder(d = 17, h = 3, center = true); translate([s * 17, -8, 29]) cube([4, 16, 3]); }
  translate([0, 0, axis_z]) rotate([90, 0, 0]) { cylinder(r1 = 11, r2 = 7, h = 24); translate([0, 0, 24]) cylinder(r1 = 7, r2 = 5.4, h = 46); translate([0, 0, 70]) cylinder(r1 = 5.4, r2 = 4.6, h = 146); }
  translate([0, 0, axis_z]) rotate([-90, 0, 0]) { cylinder(r1 = 11, r2 = 7.5, h = 19); cylinder(r = 5.5, h = 24); }
  hull() { translate([-3, -212, 38.5]) cube([6, 1, 5]); translate([0, -240, 38.5]) rotate(-20) translate([-9, -9, 0]) cube([18, 22, 3]); }
  hull() { translate([8, -240, 40]) sphere(1.3); translate([19, -252, 47]) sphere(.9); }
}
module weight() translate([0, 23, axis_z]) rotate([-90, 0, 0]) { cylinder(d1 = weight_d - 2, d2 = weight_d, h = 1); translate([0, 0, 1]) cylinder(d = weight_d, h = 17); translate([0, 0, 18]) cylinder(d1 = weight_d, d2 = weight_d - 2, h = 1); }
module stub() translate([0, 42, axis_z]) rotate([-90, 0, 0]) { cylinder(r = 5.4, h = 9); for (i = [1, 4, 7]) translate([0, 0, i]) cylinder(r = 6, h = 1.8); }
module cartridge() rotate(0) translate([0, -238, 0]) rotate(-20) hull() { translate([-7, -8, 37]) cube([14, 18, 1.5]); translate([-3, -10, 31.2]) cube([6, 12, 1]); }
module lever() {                                    // the grooved silver rod, up on its catch: leaning out and back (photo)
  translate([10, lever_y, lever_z]) sphere(2.4);
  p = [10, lever_y, lever_z]; q = [34, lever_y + 11, lever_z + 23]; d = q - p;
  function on(t) = p + d * t;
  hull() { translate(on(0)) sphere(1); translate(on(.55)) sphere(1.2); }
  hull() { translate(on(.55)) sphere(1.6); translate(on(1)) sphere(2.2); }
  for (t = [.66, .73, .8]) hull() { translate(on(t)) sphere(2.6); translate(on(t + .015)) sphere(2.6); }
}

// ---- the add-ons ----
module clip() {                                     // on the slim part of the lever: a split ring, and a peg for the pull
  p = [10, lever_y, lever_z]; d = [24, 11, 23]; c = p + d * .36; a = -atan2(11, 23) - 32;
  peg = [c.x, lever_y - 6.5 * sin(a), lever_z + 6.5 * cos(a)];
  hull() { translate(c - d * .04) sphere(2); translate(c + d * .04) sphere(2); }
  hull() { translate(c) sphere(1.2); translate(peg) sphere(1.1); }
  translate(peg) rotate([0, 90, 0]) cylinder(d = 1.5, h = 23.6 - c.x);
}
module outline() difference() {                     // follows the arm's round base, and widens to the back for the motors
  at_edge(4) offset(5) offset(-5) union() {
    hull() for (p = [[-14.5, 61], [-14.5, 79.5], [39, 61], [39, 79.5]]) translate(p) circle(6);
    hull() { translate([-14.5, 61]) circle(6); translate([39, 61]) circle(6); translate([39, 13]) circle(6); translate([-14.5, 27]) circle(6); translate([16, 10]) circle(5); }
  }
  circle(pillar_d / 2 + gap);
  offset(gap) foot();
  translate([-60, -46]) square([110, 50]);
}
module body(inset, drop) {                          // low under the weight, one soft rise to the back
  intersection() {
    hull_layers(inset);
    translate([-60, 0, 0]) rotate([90, 0, 90]) linear_extrude(140) at_edge(3)
      polygon([[-10, -5], [-10, low - drop], [48, low - drop], [57, high - drop], [120, high - drop], [120, -5]]);
  }
}
module hull_layers(inset) for (l = [[0, .8, 1.6], [.8, 12, 0], [12, 30, 0]]) translate([0, 0, l[0]]) linear_extrude(l[1] - l[0] + .01) offset(-inset - l[2]) outline();
module shell() difference() {
  minkowski() { difference() { body(1.2, 1.2); translate([-100, -100, -10]) cube([200, 200, 11.2]); } sphere(1.2, $fn = 16); }
  translate([0, 0, -.01]) body(wall, wall);
  for (p = [A, B]) translate([p.x, p.y, 0]) cylinder(d = wire_d + .3, h = 40);
  translate([33, 24, 0]) linear_extrude(40) at_edge(1.5) square([5, 8], center = true);      // the sensor's window
  translate([20.9, 0, 0]) hull() for (y = [0, 36], z = [9, 30]) translate([0, y, z]) sphere(d = 3.6);   // the pull
  translate([8, 82, -1]) cube([12, 20, 2.2]);                                               // the flat cable
}
module skirt() translate([0, 0, 0]) linear_extrude(1.2) offset(-1.6) outline();           // the floor, on removable tape
module window() translate([33, 24, low - 1]) linear_extrude(.8) at_edge(1.5) square([5, 8], center = true);
module finger(p, r, a) translate([p.x, p.y, 0]) rotate(-a) {                               // one bent wire: shaft, reach, post
  translate([0, 0, 2]) cylinder(d = wire_d, h = finger_z - 2); translate([0, 0, finger_z]) sphere(d = wire_d);
  translate([0, 0, finger_z]) rotate([-90, 0, 0]) cylinder(d = wire_d, h = r); translate([0, r, finger_z]) sphere(d = wire_d);
  translate([0, r, finger_z]) cylinder(d = wire_d, h = post_top - finger_z);
}
module sleeve(p, r, a) translate([p.x, p.y, 0]) rotate(-a) translate([0, r, 33]) { cylinder(d = 3, h = post_top - 33 + .5); translate([0, 0, post_top - 32.5]) sphere(d = 3); }
module servo_body(x) translate([x, crank_y - 5, crank_z - servo.z / 2]) { cube(servo); translate([servo.x * .72, -3.8, 0]) cube([1.2, servo.y + 7.6, servo.z]); }
module stepper() translate([2, crank_y, crank_z]) rotate([0, -90, 0]) {                  // GM15BY-VSM1527-100-10D (maker's drawing)
  translate([-6, -5, 0]) cube([12, 10, 9]); translate([0, 0, 9]) cylinder(d = 15, h = 11); translate([0, 0, 20]) cylinder(d = 6, h = 1);
  translate([0, 0, -10]) cylinder(d = 3, h = 10);
}
module groove(r) rotate_extrude() difference() { translate([0, -1.5]) square([r + .5, 3]); translate([r + .5, 0]) circle(.6, $fn = 24); }
module drum() translate([0, crank_y, crank_z]) rotate([0, 90, 0]) difference() {
  union() { for (x = [xa, xb]) translate([0, 0, x]) groove(rd); translate([0, 0, xa]) cylinder(r = rd - .6, h = xb - xa); }
  translate([0, 0, -1]) cylinder(d = 3.1, h = 13.1);
}
module pulley(p, r, l) translate([p.x, p.y, l]) groove(r);
module home_switch() translate([5, 71, 4]) cube([8, 4, 7]);                                // tells the program where the middle is
module lift_servo() { translate([servo.x + 46, 0, 0]) mirror([1, 0, 0]) servo_body(servo.x - .2 + 3); translate([22.6, crank_y, crank_z]) rotate([0, 90, 0]) cylinder(d = 4, h = 2); }
module lift_crank() translate([20.8, crank_y, crank_z]) rotate([0, 90, 0]) { cylinder(d = 7, h = 1.8); hull() { cylinder(d = 5, h = 1.8); translate([7.5, 0, 0]) cylinder(d = 1.5, h = 1.8); } }
module sensor() translate([24, 11, 6.6]) { cube([18.2, 25.8, 1.6]); translate([6.5, 10.5, 1.6]) cube([4, 5, 2.4]); }
module cable() { translate([9, 80, .2]) cube([10, 7.4, .4]); translate([9, back, -30]) cube([10, .4, 30.6]); }
module platter_cradle() translate([-171.5, 38.6, 0]) difference() { linear_extrude(3.5) at_edge(3) square([30, 22], center = true); translate([0, 0, 1]) linear_extrude(5) square([25.8, 18.2], center = true); }
module platter_sensor() translate([-171.5, 38.6, 1]) { translate([-12.9, -9.1, 0]) cube([25.8, 18.2, 1.6]); translate([-2, -2.5, 1.6]) cube([4, 5, 2.4]); }
module pico_box() translate([-330, 127, -45]) minkowski() { linear_extrude(12.6) at_edge(3) square([58, 28], center = true); sphere(1, $fn = 16); }

if (part == "plinth") plinth(); else if (part == "feet") feet(); else if (part == "shelf") shelf();
else if (part == "glass") glass(); else if (part == "mat") mat(); else if (part == "record") record();
else if (part == "label") label(); else if (part == "spindle") spindle(); else if (part == "base") base();
else if (part == "cue_top") cue_top(); else if (part == "cue_bar") cue_bar(); else if (part == "arm") arm();
else if (part == "weight") weight(); else if (part == "stub") stub(); else if (part == "cartridge") cartridge();
else if (part == "lever") lever(); else if (part == "clip") clip(); else if (part == "shell") shell(); else if (part == "floor") skirt();
else if (part == "window") window(); else if (part == "finger_a") finger(A, RA, pa); else if (part == "finger_b") finger(B, RB, pb);
else if (part == "sleeve_a") sleeve(A, RA, pa); else if (part == "sleeve_b") sleeve(B, RB, pb);
else if (part == "stepper") stepper(); else if (part == "drum") drum(); else if (part == "home_switch") home_switch();
else if (part == "pulley_a") pulley(A, ra, la); else if (part == "pulley_b") pulley(B, rb, lb); else if (part == "lift_servo") lift_servo();
else if (part == "lift_crank") lift_crank(); else if (part == "sensor") sensor();
else if (part == "cable") cable(); else if (part == "platter_cradle") platter_cradle(); else if (part == "platter_sensor") platter_sensor();
else if (part == "pico_box") pico_box();

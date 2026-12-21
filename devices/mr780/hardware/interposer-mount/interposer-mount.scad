// MR 780: printed mount that holds the interposer on the steel U bracket above the main board.
// X runs along the bracket from its left end (amp's front towards you), Y to the rear, Z = 0 on the channel floor.
// Millimetres. Print in PETG or ASA, as exported (platform on the bed, tongue up), no supports.

part = "print"; // "print", "assembly", or "fit" (short piece to try in the channel)

// Measured with calipers, 2026-12-19
channel_w = 12.3;  // inside width of the U
hole_d = 2.9;      // hole in the bracket
// NOT MEASURED: estimates, replace before printing the full part
wall_h = 8;        // depth of the U, floor to the top of the walls
hole_x = 8.5;      // bracket end to the centre of the end hole (scaled from the photo)
hole2_x = 64.5;    // same, next hole, which carries a cable tie (scaled from the photo)
head_d = 7.5;      // pocket for the screw head and the screwdriver

// Interposer (../interposer/interposer.kicad_pcb)
pcb = [42, 76, 1.6];
pcb_x = 29;        // board's left edge: clear of the heatsink (about the first 10 mm), J1 about in line with CN8's flat

fit = 0.4;         // total side play of the tongue in the channel
tie_gap = 3;       // air between the walls and the platform, for the cable ties
plate_t = 5;
tail_h = 3.5;      // blind pockets for the header tails: 1.5 mm of plastic stays under them
under_head = 1.6;  // plastic under the screw head
skin = 0.2;        // one layer closing the screw hole, so the pocket bridges cleanly; the screw breaks it
$fn = 48;

z_plate = wall_h + tie_gap;
z_top = z_plate + plate_t;
tongue_x0 = hole_x - 5;
tongue_x1 = hole2_x - 7.5;
tongue_w = channel_w - fit;

// Box in the board's own coordinates (y down from the J1 edge, as in KiCad)
module bbox(x0, x1, y0, y1, z, h)
  translate([pcb_x + x0, pcb.y/2 - y1, z]) cube([x1-x0, y1-y0, h]);

module tongue(top) difference() {
  translate([tongue_x0, -tongue_w/2, 0]) cube([tongue_x1-tongue_x0, tongue_w, top]);
  // bottom edges broken, for the bend radius of the steel
  for (s = [-1, 1]) translate([50, s*tongue_w/2, 0]) rotate([45, 0, 0]) cube([200, 1.2, 1.2], center=true);
}

module screw() {
  translate([hole_x, 0, -1]) cylinder(d=hole_d+0.5, h=1+under_head-skin);
  translate([hole_x, 0, under_head]) cylinder(d=head_d, h=100);
}

module mount() difference() {
  union() {
    tongue(z_plate+0.01);
    bbox(0, pcb.x, 0, pcb.y, z_plate, plate_t);
    translate([tongue_x0, -tongue_w/2, z_plate]) cube([pcb_x-tongue_x0+1, tongue_w, plate_t]);
  }
  screw();
  // Pico header tails: x 20.8 and 38.5, y 23.8 to 72; J3: x 39.4, y 3 to 16
  bbox(18.6, 23, 21.5, 74.3, z_top-tail_h, 10);
  bbox(36.3, 40.7, 21.5, 74.3, z_top-tail_h, 10);
  bbox(37.2, 40.7, 1.2, 18, z_top-tail_h, 10);
}

module bracket() color("dimgray") difference() {
  translate([0, -channel_w/2-0.9, -0.9]) cube([184, channel_w+1.8, wall_h+0.9]);
  translate([-1, -channel_w/2, 0]) cube([200, channel_w, 50]);
  for (x = [hole_x, hole2_x, 119.5, 175.5]) translate([x, 0, -5]) cylinder(d=hole_d, h=20);
}

module board(z) {
  color("green") bbox(0, pcb.x, 0, pcb.y, z, pcb.z);
  color("ivory") { bbox(7, 35, 0.5, 6, z+1.6, 2.5); bbox(0.5, 6, 12.5, 40.5, z+1.6, 2.5); }
  color("black") for (x = [20.8, 38.5]) bbox(x-1.25, x+1.25, 22.5, 73.3, z+1.6, 8.5);
  color("seagreen") bbox(19, 40, 22.4, 73.4, z+12.6, 1);
}

if (part == "assembly") {
  bracket();
  color("orange") mount();
  board(z_top + 18); // lifted, to show the platform
}
else if (part == "fit") rotate([180, 0, 0]) difference() {
  intersection() { tongue(wall_h+2); translate([0, -50, -1]) cube([25, 100, 50]); }
  screw();
}
else rotate([180, 0, 0]) mount();

# <img src="public/icon-192.png" width="32" alt=""> RenderRoom Pet Home Sim

A touch-friendly workbench for the full-size PP42 pet home. Choose **PP42 · Tambour**, **PP42 · Hinged sides**, or **PP42 · Flush latches** from the header. All three use the same roof, carrying handle, base, feet, and shell joinery.

## Flush latches

- R24 uses one recessed paddle per side door. The paddle, bezel, and separate safety slider sit below the door face at rest. The fixed front grille and 100° rear hinges follow the Hinged sides assembly.
- The paddle cam retracts the spring-loaded bolt 15.4 mm. With the door closed, releasing the paddle seats the bolt 12.3 mm into a blind jamb pocket behind the exterior skin.
- The 8 mm safety slider blocks paddle lift when engaged. Use **Side doors** to move each safety independently. The open command releases the safety first. Closing holds the paddle through the swing, then releases it to seat the bolt.

Run `PYTHONPATH=cad python cad/verify_flush_latch.py` with the workflow's Python dependencies to verify the cam, safety gate, bolt capture, and door sweep.

## Hinged sides

- The fixed diamond-mesh grille seats over the original 34 × 23 in front opening. Six P26 plastic bolts and P27 inside nuts use the same custom coarse thread as the tambour model's side vents.
- Each side grille sits flush in a 7.2 mm rebate and swings outward up to 100° on two rear hinges. The hinge barrels project 11.2 mm, with 1 mm clearance between each pin head and the panel face. Recessed pockets clear the moving hinge links.
- Each door has an upper and lower bolt. Lift each tab 3.175 mm, slide it 52 mm, and let it drop into its end catch. Each blade enters the longer keeper by 39 mm when locked. The simulator operates both bolts on a door as a pair and retracts them before opening.
- Use **Side doors** to operate each door independently. Fullscreen **Quick actions** opens or closes either door and can lock all four bolts when the doors are closed. **Assembly order** shows the steps for the selected configuration.

Run `PYTHONPATH=cad python cad/verify_side_access.py` with the workflow's Python dependencies to check the front hardware pattern, latch travel and door sweep.

## Viewer and tambour controls

- **Tambour door** opens, closes, or scrubs to an intermediate position in the assembled view. Slats move as rigid sections and the 4 mm hinge webs flex between them. The shared animation speed also controls door playback. Select the door in Parts to inspect its motion in isolation.
- **Inside door grip** is a rounded pull on the bottom rail with a shallow 5 mm finger scoop. Reach behind its lip when the door is stowed overhead.
- **Doorway lead-in** adds an 8 mm × 45° inside header bevel where the pull rail turns under the roof.
- **Back panel support** projects 38.1 mm (1.50 in) from the inside face, level with the side guides. Both ends have 6.35 mm (0.25 in) of clearance to the guides. The fully open door extends over this integral ledge.
- **Door latches** lift 3.175 mm, slide 52 mm and drop into catches at both ends. The retracted tails project 12.7 mm inboard of the housings. The deeper jamb pockets stay centered in the 19.05 mm front panel. Operate each latch in the door controls, or both from fullscreen **Quick actions**. The open command releases and retracts any extended bolt before lifting the door.
- **Fullscreen** fills the viewport with the assembly. Use **Quick actions** for the door and in-order playback. Click or swipe the bottom **Controls** tab for the full controls.
- **Section view** exposes the interior with an X, Y, Z, or custom cut plane. Scrub the offset, enter an exact value, or flip the retained side.
- **Edge outlines** trace part edges and seams. Use the outlined box beside the camera controls in the regular or fullscreen viewer.
- **Exploded view** separates the assembly smoothly. **Assembly order** keeps removed parts visible in their parked positions. Playback shows the current action in red under the camera dropdown. Identical moving parts share a part number and quantity, such as P28 ×10. **Manual** moves one selected component independently.
- The selected component turns orange and displays its part number. Click or tap empty space in the viewport to clear the selection. Select a screw or cross dowel to trace its installation direction, or isolate a component for close inspection.
- Import and name local STL, OBJ/MTL, GLB/glTF, PLY, FBX, 3MF, DAE, STEP/STP, IGES/IGS, and BREP models. Select one model and its companion files. Imports are saved in this browser using IndexedDB. Imported files support individual inspection and manual and exploded views.

## R20 assembly order

Dry-fit the shell, base, and roof first. Check the wall diagonals, all 14 base locators, and the ten L-tab hole pairs.

1. Join the two side panels to the front. Insert each flat bolt with its long nose toward the jamb and snap on its thumb tab. Lift and retract both bolts, lower them into their catches, and feed the tongue end onto the side guides. Lower the tongue into the sill, then dry-fit the rear panel and open the door over its support ledge before bonding.
2. Fit the six feet to the base using the screws and wide washers above and the plain washers and locknuts below.
3. Bond the 14 base locators and lower the wall shell vertically onto the base.
4. Fasten the ten integral L-tabs through the floor and allow the bonded base joint to cure.
5. Assemble the grip and cup using the two screws from below.
6. Install the cup into the roof and secure the backing ring at the four aligned corners.
7. Fit the ten cross dowels from inside and align their centered threads with the roof screw holes.
8. Seat each rigid grille in its outside rebate at the four corner holes. Install the plastic bolts from outside and finger-tighten the matching nuts from inside.
9. Lower the roof with the handle installed onto the 16 dry locating tabs, four per wall. The front and back each use four evenly spaced locators, clear of the roof screws. Guide the continuous skirt into the matching upper wall rebates.
10. Fit the ten roof washers and screws.
11. Press the curved soft caps over the roof screws with their low sides toward the nearest edge. Press the four small hex plugs into the handle-flange screw drives.

Reverse playback retraces the CAD motions. The wall and floor joints are bonded in the finished enclosure.

## Hardware references

The viewer uses nominal geometry for metal fasteners. The R20 [drill map](cad/Drill_Map_mm.csv) and [joinery map](cad/Joinery_Map_mm.csv) cover the tambour configuration. The plastic grille bolts use a custom Ø6.16 × 1.50 mm coarse thread. The roof cap bead is Ø11.74 mm in its free state and fits a nominal Ø11.50 mm counterbore.

| Application | Specification | Source drawing |
| --- | --- | --- |
| Feet and grip | ISO 7380-1 M6 × 30 foot screw and M5 × 30 grip screw | [Aspen Fasteners](https://www.aspenfasteners.com/content/pdf/Metric_ISO_7380_spec.pdf) |
| L-tabs and handle flange | ISO 10642 M5 × 30 floor screw and M6 × 30 flange screw | [Böllhoff](https://eshop.boellhoff.de/out/media/pdf/ISO_10642_Stahl_10.9___en.pdf) |
| Floor and foot bearing washers | ISO 7093-1 M5 and M6 wide washers | [Würth](https://marketplacemedia.witglobal.net/source/marketplace/stmedia/wuerth/documents/documents/std.lang.all/29208071.pdf) |
| Roof, foot nuts and flange | ISO 7089 M5 and M6 plain washers | [Fasten.it](https://www.fasten.it/en/norms/norm/din_en_iso_7089) |
| Handle flange | DIN 1587 M6 cap nut | [Böllhoff](https://eshop.boellhoff.de/out/media/pdf/DIN_1587_Messing___en.pdf) |
| Feet and L-tabs | DIN 985 M6 and M5 low locknuts | [Bossard](https://www.tme.eu/Document/9a8e6c7f2c2698cc4119716d93b537bd/B6_BN161.pdf) |
| Roof | Centered M5 × 0.8 cross dowel, Ø8 × 12 mm, with ISO 7380-1 M5 × 25 screw | [The Insert Company](https://www.theinsertcompany.com/cross_dowels.php) |

## Run locally

Use Python 3.12 and Node 22 or later.

```sh
pip install cadquery==2.7.0 manifold3d==4.0.0
npm ci
npm run models
npm run dev
```

## Deployment

The **Build and publish RenderRoom** workflow generates the CAD meshes and the static site, saves the `renderroom-site` artifact, and publishes through GitHub Pages. The deployment job links to the live simulator.

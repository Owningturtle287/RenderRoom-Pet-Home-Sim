# RenderRoom Pet Home Sim

A touch-friendly workbench for the full-size PP42 R09 pet home. The segmented tambour door rides on one 25.4 mm projecting, 12.7 mm thick curved ledge per side. The tapered tongue seats in the shallower front sill, placing the closed mesh 5.15 mm behind the inside face of the frame. The overhead run passes below the original recessed carrying-handle cup with 5.44 mm of nominal clearance. Overall size is 1066.8 × 711.2 × 802.64 mm.

- **Tambour door** opens, closes, or scrubs to an intermediate position in the assembled view. Slats move as rigid sections and the 4 mm hinge webs flex between them. The shared animation speed also controls door playback. Select the door in Parts to inspect its motion in isolation.
- **Exploded view** separates the assembly smoothly. **Assembly order** follows the nine R09 shop steps in either direction. **Manual** moves one selected component independently.
- The Parts menu includes 16 fabricated pieces and 122 purchased hardware pieces. Select a screw or cross dowel to trace its installation direction, or isolate a component for close inspection.
- Import and name local STL, OBJ/MTL, GLB/glTF, PLY, FBX, 3MF, DAE, STEP/STP, IGES/IGS, and BREP models. Select one model and its companion files. Imports are saved in this browser using IndexedDB. Imported files support individual inspection and manual and exploded views.

## R09 assembly order

Dry-fit the shell, base, and roof first. Check the wall diagonals, all 14 base locators, and the ten L-tab hole pairs.

1. Join the two side panels to the front. Set both door edges on the rear ends of the ledges, feed the tongue first, and lower it into the sill. Dry-fit with the roof and handle in place before bonding the rear panel.
2. Fit the six feet to the base using the screws and wide washers above and the plain washers and locknuts below.
3. Bond the 14 base locators and lower the wall shell vertically onto the base.
4. Fasten the ten integral L-tabs through the floor and allow the bonded base joint to cure.
5. Assemble the grip and cup using the two screws from below.
6. Install the cup into the roof and secure the backing ring at the four aligned corners.
7. Fit the ten cross dowels from inside and align their centered threads with the roof screw holes.
8. Lower the roof with the handle installed onto the 18 dry locating tabs while guiding its skirt into the square exterior rebates.
9. Fit the ten roof washers and screws.

Reverse playback retraces the CAD motions. The wall and floor joints are bonded in the finished enclosure.

## Hardware references

The viewer uses nominal fastener geometry, with simplified threads. Use the [drill map](cad/Drill_Map_mm.csv) and [joinery map](cad/Joinery_Map_mm.csv) for the fastener and locator coordinates. The R09 shop guide covers the new track and sill geometry.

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

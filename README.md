# RenderRoom Pet Home Sim

A light, touch-friendly workbench for the PP42 revision 03 pet home. The viewer uses the delivered R03 CadQuery solids, including concealed tabs and blind pockets and the enlarged recessed handle. The assembly opens at its nominal full size of 1066.8 × 711.2 × 802.64 mm.

- **Exploded view** separates the full assembly smoothly. **Assembly order** steps through the R03 shop-guide process in either direction. **Manual** moves the selected component independently.
- The Parts menu includes each of the 25 CAD components and all 122 hardware pieces. Select a screw to see its insertion axis, or isolate any component to inspect it. The hardware overlay is optional.
- Import and name local STL, OBJ/MTL, GLB/glTF, PLY, FBX, 3MF, DAE, STEP/STP, IGES/IGS, and BREP models. Select one model along with any companion files. Imported files are saved in this browser using IndexedDB. Imported models support inspection and manual/exploded views. The chronological sequence describes this specific R03 assembly.

## Hardware references

The hardware meshes reproduce nominal fits and socket geometry from the product drawings. Shanks and bores use nominal envelopes for visualization. The R03 drill map and installation notes govern fabrication and hardware selection.

| Application | Specification | Source CAD or drawing |
| --- | --- | --- |
| Floor angles and feet | ISO 7380-1 M6 × 1 × 30 button screw | [STEP](https://normtorial.com/dl/iso7380/m6x30/normtorial-iso7380-m6x30.step) |
| Grip | ISO 7380-1 M5 × 0.8 × 30 button screw | [STEP](https://normtorial.com/dl/iso7380/m5x30/normtorial-iso7380-m5x30.step) |
| Handle flange | ISO 10642 M6 × 1 × 30 countersunk screw | [STEP](https://normtorial.com/dl/iso10642/m6x30/normtorial-iso10642-m6x30.step) |
| Floor angles and foot heads | ISO 7093-1 M6 wide washer, Ø6.4 × Ø18 × 1.6 | [STEP](https://normtorial.com/dl/iso7093/m6/normtorial-iso7093-m6.step) · [Würth drawing](https://marketplacemedia.witglobal.net/source/marketplace/stmedia/wuerth/documents/documents/std.lang.all/29208071.pdf) |
| Foot nuts and handle flange | ISO 7089 M6 washer, Ø6.4 × Ø12 × 1.6 | [STEP](https://normtorial.com/dl/iso7089/m6/normtorial-iso7089-m6.step) |
| Floor angles and handle flange | DIN 1587 M6 cap nut | [Böllhoff drawing](https://eshop.boellhoff.de/out/media/pdf/DIN_1587_Messing___en.pdf) |
| Feet | DIN 985 M6 low locknut | [Bossard drawing](https://www.tme.eu/Document/9a8e6c7f2c2698cc4119716d93b537bd/B6_BN161.pdf) |

## Run locally

Use Python 3.12 and Node 22 or later.

```sh
pip install cadquery==2.7.0
npm ci
npm run models
npm run dev
```

## Deployment

The **Build and publish RenderRoom** workflow builds the CAD assets and the static site, saves the `renderroom-site` artifact, and deploys through GitHub Pages. On first use, select **GitHub Actions** in the repository's **Settings → Pages → Source**. The deploy job and workflow summary show the live link. The `renderroom-site` artifact can also be extracted and served with a local static HTTP server.

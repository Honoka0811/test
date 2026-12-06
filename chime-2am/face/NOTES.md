# relief2d: relit height-field scare face

**How it works** (`render.py`, numpy/scipy/Pillow only; `./make.sh` regenerates all 24 frames in about 2.5 min on 4 cores (`NPROC=4`), `SCALE=0.5 ./make.sh` takes about 1.5 min as a preview)
- Head coordinates: u, v in units of 500 px, with the origin at the midpoint between the eyes. The height map is a superellipse head (PCHIP outline w(v) and midline depth d(v)) plus analytic bumps and hollows: brow ridge, eye sockets, eyeball domes, lids, nose bridge/tip/alae/nostrils, philtrum, muzzle, lips, nasolabial folds, cheekbones/hollows, chin, forehead wrinkles, fine pore and lump noise. A separate neck has tendons that strain as the jaw opens.
- Animation is done by warping the evaluation coordinates. A per-pixel bisection inverts the jaw map in two branches, upper and lower lip, and the pixels between them become the mouth cavity. On top of that: lip lift, mouth widening, and head roll and jitter. The light stays fixed in image space.
- Lighting: one point light above the face and toward the camera (`LIGHT`), with inverse-square falloff, Lambert shading mixing fine and blurred normals, and Blinn specular with a wet term on the lips. Cast shadows come from a column horizon scan toward the light, with penumbra and extra horizontal blur to mimic the tube. Occlusion is estimated at three blur scales. A 5% floor keeps the shadows from going pure black.
- Eyes, cavity and teeth are shaded analytically: sclera lit from below, dark iris, a sharp tube catchlight, a wet waterline, and irregular upper teeth in the upper lip's shadow.
- Hair: about 1900 strands in wet clumps, drawn with PIL at 2x supersampling and shaded with Kajiya-Kay. They follow arcs from a centre part and hang as curtains. Three stray clumps cross the face. Tips lag behind head motion and sway. The hair casts a shadow on the skin.

**Parameters most worth tuning**
- `params()`: the jaw curve `Js`, eye opening `eu`/`el`, and roll/jitter.
- `LIGHT`: the height and frontality of the light, which set how long the nose and brow shadows are.
- Socket albedo and the `El` sclera light.
- The hair `spec` strength.
- Lip, nose and dome amplitudes in `render_skin`.

**Revision (judges' fixes)**
- Light moved higher and closer (`LIGHT = (0.06, -3.8, 3.3)`), with extra falloff toward the jaw sides and down the face. The face now reads as islands of light: forehead, nose bridge and cheekbone tops.
- Eyes: the upper sclera is in shadow (`El` ramps up only in the lower part), an upper-socket darkening sits under the brow, the iris is near-black, smaller and raised under the lid. Each eye has its own gaze and size, and the waterline is reddish.
- Nose about 15% shorter, mouth moved up (`vm` 0.85). Nostrils are smaller crescents, and a weak bounce from below lifts the nose underside so it is no longer a black slot.
- Pen-stroke eyebrows removed. They are replaced by a soft, sparse albedo smudge under the brow ridge.
- Skin: grey-blue base, half the lump relief, more pores and mottling, shallower cheek hollows and a softer cheekbone underside.
- Hair: a messy zigzag part with strands crossing it, which removes the bright seam line. Crown spec is weaker, and an along-strand brightness noise breaks the glossy bands. The 3 thick stray cables became 6 wispier clumps: one crosses the open mouth, one sticks to the cheek, one runs down the nose.
- Mouth: a wet highlight on the lower lip and a dim tongue deep in the cavity.
- Matte: the neck lump noise had leaked alpha above the crown. It is now limited to the neck.

**Known weaknesses**
- Under the top light there is still a horizontal dark band on the cheeks, below the cheekbones.
- The crown still shows faint horizontal streaks.
- The jaw opens fully by frame 2. The hold is almost static: there is no lunge push and only a small tremor.
- In frame 00 the ghost neck is still visible below the chin.
- The chin fades into the bottom border when the jaw is fully dropped.

# Blender Image Role Audit

Two Image Texture nodes can point to the same Blender Image datablock. Changing
the image's color-space tag through one node changes the interpretation for
both. The audit flags when one Image datablock is used as both color-managed RGB
and raw numeric RGB. It reports uses across materials without touching the file.

Run with Blender 4.3+ (no add-on or network):

    blender -b --factory-startup --disable-autoexec asset.blend --python-exit-code 3 --python blender_image_role_audit.py
    blender -b --factory-startup --disable-autoexec asset.blend --python-exit-code 3 --python blender_image_role_audit.py -- --strict-tags
    python3 -B -m unittest discover -s tests -v

The CLI emits a single JSON line prefixed `BLENDER_IMAGE_ROLE_AUDIT` among
Blender's logs. Status 0 passes the checked scope; 1 reports conflicts; 2 is
invalid CLI usage; 3 is a Blender script exception. Check for the JSON line as
well as the exit code. Default flags mixed-use images only. Optional strict
tags also flags a color-only image marked as data or a data-only image not
marked as data. This uses Blender's active OCIO data flag rather than guessing
from filenames or requiring a particular color space such as sRGB.

The audit follows top-level active Material Output Surface -> Principled BSDF,
and direct Image Texture routes through Reroute, roughness/metallic RGB
Separate Color, and Normal Map Color. Supported endpoints are Base Color,
Emission Color, Roughness, Metallic and Normal. Alpha output is counted as
neutral: its value does not require a second RGB interpretation. It inspects
material datablocks whether or not assigned to a scene object. Group nodes,
shader mixes, ramps and other unsupported links appear as unresolved, not as
passes for that path. It does not trace through arbitrary shader processing,
load the source texture files, check image contents/path collisions or test
the final render. A matching filepath alone is not a conflict if the two
Image datablocks are distinct.

To make a reproducible demo (writes a new file):

    blender -b --factory-startup --disable-autoexec --python tests/make_fixture.py -- mixed demo.blend

"""Inspect shared image interpretation in a Blender project's supported shader paths."""
import argparse
from collections import defaultdict
import json
import sys

import bpy

# A non-color label belongs to Image, not to an Image Texture node.
ROLES = {"Base Color": "color", "Emission Color": "color",
         "Roughness": "data", "Metallic": "data", "Normal": "data"}

def source(socket):
    """Follow active single-input links and unmuted Reroute nodes."""
    seen = set()
    while socket is not None:
        key = socket.as_pointer()
        if key in seen:
            return None, "reroute_cycle"
        seen.add(key)
        links = [link for link in socket.links if link.is_valid and not link.is_muted]
        if not links:
            return None, "unlinked"
        if len(links) != 1:
            return None, "multiple_links"
        output = links[0].from_socket
        node = output.node
        if node.mute:
            return None, "muted_node"
        if node.type != "REROUTE":
            return output, None
        socket = node.inputs[0]
    return None, "missing_socket"

def image_use(socket, slot):
    output, why = source(socket)
    if output is None:
        return None, why
    node = output.node
    if slot == "Normal":
        if node.type != "NORMAL_MAP" or output.name != "Normal":
            return None, "unsupported_normal_path"
        output, why = source(node.inputs.get("Color"))
        if output is None:
            return None, why
        node = output.node
    if node.type == "SEPARATE_COLOR":
        if node.mode != "RGB" or slot not in ("Metallic", "Roughness"):
            return None, "unsupported_separate_color"
        output, why = source(node.inputs.get("Color"))
        if output is None:
            return None, why
        node = output.node
    if node.type != "TEX_IMAGE":
        return None, "unsupported_texture_path"
    if node.image is None:
        return None, "empty_image_texture"
    if output.name == "Alpha":
        return (node, "alpha"), None
    if output.name == "Color":
        return (node, ROLES[slot]), None
    return None, "unsupported_image_output"

def inspect(strict_data=False):
    rows = defaultdict(list)
    images = {}
    skipped = []
    n_outputs = 0
    for material in bpy.data.materials:
        if not material.use_nodes or material.node_tree is None:
            continue
        for output in material.node_tree.nodes:
            if output.type != "OUTPUT_MATERIAL" or not output.is_active_output:
                continue
            n_outputs += 1
            shader, why = source(output.inputs.get("Surface"))
            if shader is None or shader.node.type != "BSDF_PRINCIPLED":
                skipped.append({"material": material.name_full, "output": output.name,
                                "reason": why or "non_principled_surface"})
                continue
            for slot in ROLES:
                result, why = image_use(shader.node.inputs.get(slot), slot)
                if result is None:
                    if why != "unlinked":
                        skipped.append({"material": material.name_full, "output":output.name,
                                        "socket": slot, "reason": why})
                    continue
                node, role = result
                key = node.image.as_pointer()
                images[key] = node.image
                entry = {"material": material.name_full, "output": output.name,
                         "socket": slot, "image_node": node.name, "role": role}
                if entry not in rows[key]:
                    rows[key].append(entry)
    result = []
    for key, uses in rows.items():
        image = images[key]
        uses.sort(key=lambda u: (u["material"],u["output"],u["socket"],u["image_node"]))
        roles = sorted({u["role"] for u in uses})
        mixed = "data" in roles and "color" in roles
        cs = image.colorspace_settings
        raw = bool(cs.is_data)
        tag = ("expected_data_colorspace" if "data" in roles and not raw else
               "expected_color_managed_colorspace" if "color" in roles and raw else None)
        result.append({"image": image.name_full, "colorspace": cs.name,
                       "is_data": raw, "roles": roles, "mixed_role": mixed,
                       "tag_note": None if mixed else tag, "uses": uses})
    result.sort(key=lambda row: (row["image"],json.dumps(row["uses"],sort_keys=True)))
    skipped.sort(key=lambda row: (row["material"], row["output"], row.get("socket","")))
    problems = sum(row["mixed_role"] or (strict_data and row["tag_note"] is not None) for row in result)
    return {"pass": problems == 0, "active_outputs": n_outputs,
            "inspected_images": len(result), "problem_images": problems,
            "images": result, "unresolved_paths": skipped}

def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict-tags", action="store_true",
                        help="also fail on one-role colorspace data tag mismatches")
    args = parser.parse_args(argv)
    if not bpy.data.filepath:
        parser.error("open a .blend file before running the audit")
    report = inspect(args.strict_tags)
    print("BLENDER_IMAGE_ROLE_AUDIT " + json.dumps(report, ensure_ascii=True, sort_keys=True), flush=True)
    return 0 if report["pass"] else 1

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))

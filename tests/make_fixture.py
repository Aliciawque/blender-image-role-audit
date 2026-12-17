"""Build original tiny .blend fixtures for integration checks."""
import sys
import bpy

def make(mode):
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    color = bpy.data.images.new("Shared Pixels", 1, 1)
    data = color if mode == "mixed" else color.copy()
    if data != color:
        data.name = "Independent Image"
        data.colorspace_settings.name = "sRGB" if mode == "wrong_tag" else "Non-Color"

    for title, image in (("01 Surface", color), ("02 Detail", data)):
        mat = bpy.data.materials.new(title)
        mat.use_fake_user = True
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        if title == "01 Surface":
            route = nodes.new("NodeReroute")
            links.new(tex.outputs["Color"],route.inputs[0])
            links.new(route.outputs[0],bsdf.inputs["Base Color"])
            links.new(tex.outputs["Alpha"],bsdf.inputs["Roughness"])
        else:
            split = nodes.new("ShaderNodeSeparateColor")
            links.new(tex.outputs["Color"],split.inputs["Color"])
            links.new(split.outputs["Green"],bsdf.inputs["Roughness"])
            normal = nodes.new("ShaderNodeNormalMap")
            links.new(tex.outputs["Color"],normal.inputs["Color"])
            links.new(normal.outputs["Normal"],bsdf.inputs["Normal"])
            if mode == "unresolved":
                ramp = nodes.new("ShaderNodeValToRGB")
                links.new(tex.outputs["Color"],ramp.inputs["Fac"])
                links.new(ramp.outputs["Color"],bsdf.inputs["Emission Color"])

if __name__ == "__main__":
    mode, path = sys.argv[sys.argv.index("--")+1:]
    make(mode)
    bpy.ops.wm.save_as_mainfile(filepath=path)

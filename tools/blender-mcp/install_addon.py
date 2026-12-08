import bpy
import os

addon_path = os.path.abspath("tools/blender-mcp/addon.py")
print("Installing addon from:", addon_path)
bpy.ops.preferences.addon_install(filepath=addon_path, overwrite=True)

# Find installed module name (usually 'addon')
candidates = [m for m in bpy.context.preferences.addons.keys()]
try:
    bpy.ops.preferences.addon_enable(module="addon")
    print("Enabled module: addon")
except Exception as e:
    print("Enable 'addon' failed:", e)
    import addon_utils
    for mod in addon_utils.modules():
        name = getattr(mod, "__name__", "")
        bl = getattr(mod, "bl_info", {})
        if "MCP" in str(bl.get("name", "")) or "blender" in name.lower():
            print("Candidate:", name, bl.get("name"))
            if "MCP" in str(bl.get("name", "")):
                bpy.ops.preferences.addon_enable(module=name)
                print("Enabled matched module:", name)

bpy.ops.wm.save_userpref()
print("Saved user preferences. Enabled addons containing addon/mcp:")
for k in bpy.context.preferences.addons.keys():
    if "addon" in k.lower() or "mcp" in k.lower():
        print(" ->", k)

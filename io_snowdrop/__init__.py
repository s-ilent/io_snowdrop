"""Snowdrop Blender Tools: modern character importer."""
bl_info = {'name':'Snowdrop Blender Tools','author':'Snowdrop Blender Tools contributors','version':(0,24,0),'blender':(4,5,0),'location':'File > Import','category':'Import-Export','description':'Experimental Rayman MMB22/MMB24 character importer'}

def register():
    from . import blender
    blender.register()

def unregister():
    from . import blender
    blender.unregister()

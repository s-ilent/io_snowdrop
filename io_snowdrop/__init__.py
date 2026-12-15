"""Snowdrop Blender Tools: modern character importer."""
bl_info = {'name':'Snowdrop Blender Tools','author':'Snowdrop Blender Tools contributors','version':(0,50,20),'blender':(4,5,0),'location':'File > Import','category':'Import-Export','description':'Experimental Snowdrop archive browser and modern character importer'}

def register():
    from . import blender
    blender.register()

def unregister():
    from . import blender
    blender.unregister()

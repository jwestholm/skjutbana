"""Native metre-scale shapes shared by initial authoring and fixture repairs."""
def toilet(api):
    g=api;k='home_toilet';white=g['white'];steel=g['steel']
    def oval(part,rings,stretch=1.,y=0.):
        g['profile'](k,part,rings,white,64)
        obj=g['all_parts'][k][part][-1];obj.scale.y=stretch;obj.location.y=y
        import bpy
        bpy.ops.object.select_all(action='DESELECT');obj.select_set(True)
        bpy.context.view_layer.objects.active=obj
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        obj.select_set(False)
        return obj
    # Floor-standing pedestal, continuous glazed bowl and a real recessed opening.
    oval('bowl',[(0.,.115),(.025,.132),(.07,.12),(.23,.095),(.285,.14)],1.45,-.035)
    oval('bowl',[(.245,.10),(.275,.16),(.34,.19),(.40,.20),(.425,.192),
                 (.425,.16),(.39,.155),(.325,.085),(.31,.035),(.31,0.)],1.25,-.10)
    g['box'](k,'bowl',(0,.145,.391),(.27,.235,.055),white,.018)
    # The cistern sits on the rear porcelain shelf, not beside the bowl.
    g['box'](k,'cistern',(0,.235,.615),(.35,.17,.39),white,.03)
    g['box'](k,'cistern',(0,.235,.825),(.37,.19,.035),white,.01)
    g['cylinder'](k,'cistern',(.075,.235,.8425),(.075,.235,.85),.022,steel,32)
    oval('seat',[(.43,.197),(.452,.197),(.46,.19),(.46,.151),
                 (.45,.146),(.435,.15),(.43,.197)],1.25,-.10)
    for x in (-.09,.09):g['cylinder'](k,'seat',(x,.115,.437),(x,.19,.437),.009,steel,24)


def opal_ceiling(api):
    g=api;k='home_ceiling_opal'
    g['cylinder'](k,'mount',(0,0,.183),(0,0,.23),.152,g['steel'],64)
    g['ring'](k,'mount',(0,0,.178),.169,.006,g['steel'])
    mat=g['white'].copy();mat.name='Home bathroom opal diffuser'
    node=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value=(.82,.84,.80,1.)
    node.inputs['Roughness'].default_value=.48
    node.inputs['Emission Color'].default_value=(1.,.94,.78,1.)
    node.inputs['Emission Strength'].default_value=.10
    # Closed, hollow opal dome. The light source is enclosed by the diffuser.
    g['profile'](k,'shade',[(.012,0.),(.016,.05),(.035,.12),(.075,.17),
        (.125,.184),(.16,.175),(.18,.16),(.18,.154),(.155,.168),
        (.12,.176),(.075,.162),(.04,.112),(.024,.045),(.021,0.)],mat,64)
    g['sphere'](k,'bulb',(0,0,.103),(.035,.035,.036),g['warm'])
    g['definitions'][k].setdefault('light',{})['offset_m']=[0,.103,0]


def unlit_opal_variants(scene):
    """Broken opal stays milky white, rather than borrowing dark screen glass."""
    import bpy
    material=next(m for m in bpy.data.materials if m.name.startswith('Home bathroom opal diffuser')).copy()
    material.name='Home bathroom broken opal'
    node=next(n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    node.inputs['Emission Strength'].default_value=0.
    for obj in scene.objects:
        if obj.type=='MESH' and obj.get('prop_kind')=='home_ceiling_opal' and obj.get('prop_part')=='shade' and obj.get('damage_variant'):
            obj.data.materials.clear();obj.data.materials.append(material)

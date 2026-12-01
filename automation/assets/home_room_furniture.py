"""Original fixed architecture/furniture; loose targets use the shared prop pack.

All coordinates are metres in Blender XYZ. Surfaces are emitted by the same
functions that build the furniture, so layout and debris contacts share the tops.
"""
import math
import bpy


def decorate(kind, box, material, wall, white, oak, fabric, back_center, back_width, back_height, shelf, table):
    surfaces=[]
    def top(name,x,y,width,depth,height):
        surfaces.append(dict(id=name,bounds=[x-width/2,x+width/2,y-depth/2,y+depth/2],height=height))
    top('rear',back_center,1.15,back_width,.62,back_height)
    sx,sw,sz=shelf
    top('display_shelf',sx,1.72,sw,.26,sz+.0225)
    tx,tw,td,th=table
    if tw:top('table',tx,-.5,tw,td,th)
    metal=material('Room '+kind+' dark metal',(.055,.062,.063))
    brass=material('Room '+kind+' brass',(.43,.29,.11))
    linen=material('Room '+kind+' linen',(.76,.70,.57))
    def cylinder(pos,radius,depth,mat):
        bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=radius,depth=depth,location=pos)
        o=bpy.context.object;o.data.materials.append(mat)
        bevel=o.modifiers.new('Soft fixture edge','BEVEL');bevel.width=.008;bevel.segments=2
        for p in o.data.polygons:p.use_smooth=True
        return o
    def ellipsoid(pos,scale,mat):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,location=pos)
        o=bpy.context.object;o.scale=scale;o.data.materials.append(mat)
        for p in o.data.polygons:p.use_smooth=True
        return o
    # Visible mouldings, skirting, flooring and a real ceiling plane.
    box((0,0,2.835),(5.8,3.8,.07),white)
    for z,h in ((.065,.13),(2.72,.09)):
        box((0,1.835,z),(5.8,.045,h),white)
        for x in (-2.835,2.835):box((x,0,z),(.045,3.7,h),white)
    if kind not in ('bathroom','utility','kitchen'):
        for j in range(19):
            x=-2.85+j*.31
            box((x,0,.002),(.0012,3.7,.003),metal)
            for k in range(3):box((x+.15,-1.25+k*1.25+(j%2)*.3,.002),(.30,.001,.003),metal)
    else:
        for x in range(-9,10):box((x*.32,0,.003),(.009,3.7,.004),white)
        for y in range(-5,6):box((0,y*.32,.003),(5.7,.009,.004),white)
    # Window reveal and pleated curtains, rather than a floating pane.
    for x in (-2.34,-1.46):box((x,1.94,1.67),(.055,.08,.98),white)
    box((-1.9,1.94,1.17),(.94,.16,.055),white)
    if kind in ('living','bedroom','study'):
        box((-1.9,1.68,2.20),(1.22,.035,.035),brass)
        for side in (-1,1):
            for i in range(7):
                x=-1.9+side*(.43+i*.025)
                box((x,1.66+.018*math.sin(i*2),1.58),(.045,.065,1.16),linen)
    # Room-specific built-in furniture. Leave fronts clear of selectable props.
    if kind=='living':
        top('sofa',-1.70,1.03,1.85,.78,.495)
        rug=material('Living woven terracotta rug',(.44,.22,.15))
        box((0,-.45,.012),(3.1,1.6,.018),rug)
        for x in (-1.43,1.43):box((x,-.45,.023),(.025,1.5,.004),linen)
        # Visible cabinet doors/drawers give the TV stand a proper mass.
        box((back_center,1.15,.22),(back_width-.08,.54,.42),oak)
        for x in (back_center-.82,back_center,back_center+.82):
            box((x,.867,.26),(.76,.025,.37),white)
            box((x,.843,.34),(.18,.025,.018),metal)
        # Cushions and a recognisable three-seat sofa along the left wall.
        for x in (-2.2,-1.2):ellipsoid((x,1.23,.68),(.23,.10,.23),linen)
    elif kind=='kitchen':
        # Shaker doors and separate drawer fronts; tiled backsplash.
        for x in (back_center-1.35,back_center-.45,back_center+.45,back_center+1.35):
            for z in (.30,.66):
                box((x,.823,z),(.79,.025,.29),wall)
                box((x,.800,z+.07),(.17,.028,.018),brass)
        tile=material('Kitchen ivory glazed backsplash',(.74,.76,.66))
        for row in range(4):
            for col in range(18):
                x=-1.35+col*.235+(row%2)*.117
                if x<2.8:box((x,1.833,1.00+row*.12),(.226,.017,.111),tile)
        # Hob remains part of the large fitted counter. Extractor is a prop.
        box((.95,1.13,.912),(.63,.48,.025),metal)
        for x in (.79,1.11):
            for y in (.99,1.25):cylinder((x,y,.933),.085,.009,metal)
        for x in (tx-.60,tx+.60):
            # Chairs behind the table, not between the camera and its targets.
            box((x,-.01,.44),(.42,.42,.045),oak)
            for dx in (-.16,.16):
                for dy in (-.16,.16):box((x+dx,-.01+dy,.22),(.035,.035,.44),oak)
            box((x,.18,.72),(.43,.035,.52),wall)
    elif kind=='bedroom':
        top('bed',1.25,.1,1.25,1.75,.5525)
        # Bed already built by the plate recipe: add pillowy fabric and seams.
        for x in (.94,1.55):ellipsoid((x,.63,.61),(.27,.29,.11),linen)
        box((1.25,-.48,.57),(1.26,.40,.045),linen)
        box((-.8,1.15,.39),(1.50,.55,.76),oak)
        for z in (.16,.36,.56):
            box((-.8,.857,z),(1.44,.025,.17),white)
            for x in (-1.30,-.30):ellipsoid((x,.825,z),(.025,.025,.025),brass)
        rug=material('Bedroom dusty blue rug',(.22,.32,.39));box((1.1,-.35,.008),(2.15,2.35,.012),rug)
    elif kind=='bathroom':
        tile=material('Bathroom sage ceramic',(.30,.47,.42))
        for row in range(9):
            for col in range(19):box((-2.7+col*.30,1.836,.08+row*.15),(.292,.016,.143),tile)
        box((1.80,1.13,.40),(.65,.55,.80),oak)
        top('basin_cabinet',1.80,1.13,.65,.55,.80)
        # Basin/tap and toilet are shared destructible props, not plate pixels.
    elif kind=='study':
        # Desk pedestals, chair tucked behind, tall bookcase side uprights.
        for x in (tx-tw/2+.23,tx+tw/2-.23):
            box((x,-.50,.34),(.42,.57,.65),oak)
            for z in (.19,.41,.61):
                box((x,-.80,z),(.36,.02,.15),white);box((x,-.82,z),(.11,.025,.014),metal)
        box((tx,.02,.46),(.48,.45,.08),fabric);box((tx,.24,.77),(.48,.08,.56),fabric)
        cylinder((tx,.02,.23),.025,.40,metal)
        for i in range(5):
            t=i*math.tau/5
            arm=box((tx+.12*math.cos(t),.02+.12*math.sin(t),.055),(.26,.035,.035),metal);arm.rotation_euler.z=t
            ellipsoid((tx+.24*math.cos(t),.02+.24*math.sin(t),.035),(.035,.027,.035),metal)
        for x in (sx-sw/2-.03,sx+sw/2+.03):box((x,1.41,1.07),(.065,.43,2.12),oak)
        for z in (.35,2.1):box((sx,1.49,z),(sw+.12,.38,.045),oak)
    elif kind=='hall':
        # Distinct half-panelled entry, full-size six-panel door on the right.
        box((0,1.827,.47),(5.7,.045,.94),white)
        for x in range(-9,10):box((x*.30,1.79,.47),(.026,.025,.91),oak)
        box((0,1.78,.96),(5.7,.07,.045),oak)
        box((1.95,1.76,1.06),(.88,.07,2.12),oak)
        for x in (1.73,2.17):
            for z in (.43,1.06,1.69):box((x,1.713,z),(.33,.025,.48),white)
        ellipsoid((2.29,1.67,1.0),(.025,.025,.025),brass)
        box((.2,1.15,.69),(2.1,.55,.15),oak)
        for x in (-.65,1.05):box((x,.84,.70),(.35,.03,.11),white)
        rug=material('Hall striped runner',(.22,.33,.31));box((0,-.3,.009),(1.1,2.8,.015),rug)
        for y in range(-8,7):box((0,y*.18,.018),(1.08,.035,.003),linen)
    elif kind=='utility':
        # Utility cabinet fronts, louvres and a peg rail make this a work room.
        for x in (back_center-1.2,back_center-.4,back_center+.4,back_center+1.2):
            box((x,.826,.44),(.73,.03,.72),wall)
            box((x,.798,.67),(.20,.03,.02),metal)
        for x in (-1.3,-.4,.5,1.4,2.3):
            box((x,1.79,2.13),(.08,.14,.08),oak)
        box((.5,1.81,2.16),(3.9,.06,.12),oak)
    return surfaces


def wallpaper(mat,kind,color):
    """Small original repeat: botanical print, rosettes or fine pinstripes."""
    import numpy as np
    n=256;yy,xx=np.mgrid[:n,:n]/n
    paper=np.array([min(1.,v*.40+.45) for v in color])
    pixels=np.empty((n,n,4),dtype='f4');pixels[:,:,:3]=paper;pixels[:,:,3]=1
    ink=np.array(color)*.62
    def ellipse(cx,cy,rx,ry,angle,tone):
        dx=xx-cx;dy=yy-cy;c=math.cos(angle);s=math.sin(angle)
        mask=((dx*c+dy*s)/rx)**2+((-dx*s+dy*c)/ry)**2<1
        pixels[mask,:3]=tone
    if kind=='study':
        pixels[(xx%(.25))<.012,:3]=ink
        pixels[((xx+.024)%(.25))<.004,:3]=ink*.8
    elif kind=='hall':
        pixels[(xx%(.25))<.065,:3]=paper*.91
        for x in (.12,.62):
            for y in (.22,.72):
                ellipse(x,y,.018,.065,0,ink)
                ellipse(x,y,.065,.018,0,ink)
    else:
        for cx,cy in ((.25,.25),(.75,.75)):
            for j in range(7):
                t=j*math.tau/7
                ellipse(cx+.047*math.cos(t),cy+.047*math.sin(t),.042,.022,t,
                        (.65,.39,.35) if kind=='living' else (.57,.36,.46))
            ellipse(cx,cy,.020,.020,0,(.72,.60,.34))
            # Slim stem and angled leaves form a botanical sprig.
            mask=(np.abs(xx-cx-.035*np.sin((yy-cy)*11))<.003)&(yy>cy)&(yy<cy+.29)
            pixels[mask,:3]=ink
            for dx,dy,t in ((-.035,.13,-.65),(.055,.20,.7)):
                ellipse(cx+dx,cy+dy,.019,.060,t,ink)
    image=bpy.data.images.new('Original '+kind+' wallpaper repeat',width=n,height=n,alpha=True)
    image.pixels.foreach_set(pixels.ravel());image.pack()
    nodes=mat.node_tree.nodes;links=mat.node_tree.links
    position=nodes.new('ShaderNodeNewGeometry');sep=nodes.new('ShaderNodeSeparateXYZ');links.new(position.outputs['Position'],sep.inputs[0])
    combine=nodes.new('ShaderNodeCombineXYZ')
    for axis,source in (('X','X'),('Y','Z')):
        scale=nodes.new('ShaderNodeMath');scale.operation='MULTIPLY';scale.inputs[1].default_value=2.1
        links.new(sep.outputs[source],scale.inputs[0]);links.new(scale.outputs[0],combine.inputs[axis])
    texture=nodes.new('ShaderNodeTexImage');texture.image=image;texture.extension='REPEAT'
    links.new(combine.outputs[0],texture.inputs['Vector'])
    links.new(texture.outputs['Color'],next(n for n in nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'])

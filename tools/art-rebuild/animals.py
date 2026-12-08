"""Linhai 1983 / art rebuild: game-ready anatomical wildlife, authored in Blender.

Run: D:/Blender/blender.exe --background --python tools/art-rebuild/animals.py
Keeps the runtime's +Z forward, Y up and named limb pivots in GLB exports.
Textures are original deterministic fibre / feather studies, packed in each GLB.
"""
import bpy, math, json, shutil, sys, random
from pathlib import Path
from mathutils import Vector
import numpy as np

BASE = Path(__file__).resolve().parents[2]
OUT = BASE/'public/assets/models'
SOURCE = BASE/'blender-assets/rebuilt'
BACKUP = BASE/'blender-assets/pre-rebuild'
TEXDIR = SOURCE/'animals-textures'
for folder in (OUT, SOURCE, BACKUP, TEXDIR): folder.mkdir(parents=True, exist_ok=True)
for kind in ['boar','dog','hare','pheasant']:
    old=OUT/f'{kind}.glb'; dest=BACKUP/old.name
    if old.exists() and not dest.exists(): shutil.copy2(old,dest)

random.seed(1983)
manifest={}
ROOT=None

def clear():
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.materials):
        if not block.users: bpy.data.materials.remove(block)

def empty(name, loc=(0,0,0), parent=None):
    obj=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(obj)
    obj.location=loc
    if parent: obj.parent=parent
    bpy.context.view_layer.update()
    return obj

def attach(obj,parent=None):
    parent=parent or ROOT
    if parent:
        obj.parent=parent; obj.matrix_parent_inverse=parent.matrix_world.inverted()
    return obj

def finish(obj,mat,parent=None,smooth=True):
    obj.data.materials.append(mat)
    for p in obj.data.polygons: p.use_smooth=smooth
    attach(obj,parent)
    return obj

def image(name, data, noncolor=False):
    size=data.shape[0]
    im=bpy.data.images.new(name,width=size,height=size,alpha=True)
    im.colorspace_settings.name='Non-Color' if noncolor else 'sRGB'
    im.pixels.foreach_set(data.astype(np.float32).ravel())
    im.filepath_raw=str(TEXDIR/f'{name}.png'); im.file_format='PNG'; im.save(); im.pack()
    return im

def material(name,base,rough=.84,texture=True,seed=1,pattern='fur'):
    m=bpy.data.materials.new(name); m.use_nodes=True
    n=m.node_tree.nodes; l=m.node_tree.links; p=n.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*base,1)
    p.inputs['Roughness'].default_value=rough
    if 'Specular IOR Level' in p.inputs: p.inputs['Specular IOR Level'].default_value=.24
    if not texture: return m
    N=512; rng=np.random.default_rng(seed); y,x=np.mgrid[0:N,0:N]/N
    noise=rng.normal(0,1,(N,N))
    # Fine staggered guard hairs, broad mottling, and irregular fibre direction.
    strands=np.sin((x*172 + np.sin(y*13)*.9 + np.sin(y*57+x*4)*.15)*math.tau)
    short=np.sin((y*110 + x*31)*math.tau)
    mottles=np.sin(x*21+y*12)*np.sin(y*32-x*17)
    grain=.075*noise+.10*strands+.035*short+.11*mottles
    if pattern=='feather':
        rib=np.sin((x*25+np.abs(y-.5)*105)*math.tau)
        scales=np.sin(y*math.tau*15+np.sin(x*math.tau*10))
        grain=.09*noise+.16*rib+.16*scales
    if pattern=='horn': grain=.035*noise+.08*np.sin(x*math.tau*90)
    rgba=np.ones((N,N,4)); rgb=np.array(base)
    rgba[:,:,:3]=np.clip(rgb[None,None,:]*(1+grain[:,:,None]) + .014*noise[:,:,None],.007,.94)
    if pattern=='white': rgba[:,:,:3]=np.clip(rgb[None,None,:]*(1+grain[:,:,None]*.35),.05,.93)
    tex=n.new('ShaderNodeTexImage'); tex.image=image(name+'_color',rgba)
    l.new(tex.outputs['Color'],p.inputs['Base Color'])
    # Real tangent-space micro-normal: relief comes from fibre height, not gloss.
    height=.15*strands+.05*noise if pattern!='feather' else .18*rib+.04*noise
    gy,gx=np.gradient(height)
    norm=np.stack([-gx*.36,-gy*.36,np.ones_like(gx)],axis=-1)
    norm/=np.linalg.norm(norm,axis=-1,keepdims=True)
    rgba[:,:,:3]=norm*.5+.5
    normal=n.new('ShaderNodeTexImage'); normal.image=image(name+'_normal',rgba,True)
    nm=n.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value=.40
    l.new(normal.outputs['Color'],nm.inputs['Color']); l.new(nm.outputs['Normal'],p.inputs['Normal'])
    rgba[:,:,:3]=np.clip(rough+noise[:,:,None]*.035,.12,.98)
    rt=n.new('ShaderNodeTexImage'); rt.image=image(name+'_roughness',rgba,True)
    l.new(rt.outputs['Color'],p.inputs['Roughness'])
    return m

def mesh(name,verts,faces,mat,parent=None,uvs=None):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    ob=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(ob)
    finish(ob,mat,parent)
    uv=me.uv_layers.new(name='UVMap')
    if uvs:
        for p in me.polygons:
            for li in p.loop_indices: uv.data[li].uv=uvs[me.loops[li].vertex_index]
    else:
        for p in me.polygons:
            for li in p.loop_indices:
                co=me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv=(co.x*1.8+co.y*.28,co.z*1.8+co.y*.4)
    return ob

def ellipsoid(name,loc,scale,mat,parent=None,segments=24,rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return finish(o,mat,parent)

def loft(name,rings,mat,parent=None,n=24,sub=1):
    # ring = (centre x, centre y, centre z, horizontal radius, vertical radius)
    verts=[]; uv=[]
    for j,(cx,cy,cz,rx,rz) in enumerate(rings):
        for i in range(n):
            a=math.tau*i/n
            verts.append((cx+rx*math.cos(a),cy,cz+rz*math.sin(a)))
            uv.append((i/n,j/max(1,len(rings)-1)))
    faces=[]
    for j in range(len(rings)-1):
        for i in range(n): faces.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
    faces.extend([tuple(reversed(range(n))),tuple((len(rings)-1)*n+i for i in range(n))])
    o=mesh(name,verts,faces,mat,parent,uv)
    if sub:
        mod=o.modifiers.new('Anatomical surface','SUBSURF'); mod.levels=sub
        bpy.context.view_layer.objects.active=o
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return o

def tube(name,points,radii,mat,parent=None,n=10):
    verts=[]; uv=[]
    for j,co in enumerate(points):
        co=Vector(co)
        d=Vector(points[min(j+1,len(points)-1)])-Vector(points[max(0,j-1)])
        d.normalize(); ref=Vector((1,0,0)) if abs(d.x)<.9 else Vector((0,1,0))
        u=d.cross(ref).normalized(); v=d.cross(u).normalized()
        for i in range(n):
            a=i/n*math.tau; rad=radii[j]
            point=co+(u*math.cos(a)+v*math.sin(a))*rad
            verts.append(tuple(point)); uv.append((i/n,j/max(1,len(points)-1)))
    faces=[]
    for j in range(len(points)-1):
        for i in range(n): faces.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
    faces.extend([tuple(reversed(range(n))),tuple((len(points)-1)*n+i for i in range(n))])
    return mesh(name,verts,faces,mat,parent,uv)

def ear(name,loc,width,height,depth,mat,inside,parent=None,lean=0):
    x,y,z=loc
    # Folded lens-shaped ear with real thickness and a dark concha.
    verts=[(x-width*.5,y,z),(x+width*.5,y,z),(x+width*.42+lean,y+depth*.35,z+height*.45),
           (x+lean,y+depth,z+height),(x-width*.42+lean,y+depth*.35,z+height*.45),
           (x+lean*.35,y-.028,z+height*.38),(x+lean*.35,y+.045,z+height*.38)]
    faces=[(0,1,5),(1,2,5),(2,3,5),(3,4,5),(4,0,5),(1,0,6),(2,1,6),(3,2,6),(4,3,6),(0,4,6)]
    o=mesh(name,verts,faces,mat,parent)
    bevel=o.modifiers.new('Soft ear rim','BEVEL'); bevel.width=.012; bevel.segments=2
    bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_apply(modifier=bevel.name)
    verts2=[(x-width*.29,y-.008,z+height*.16),(x+width*.29,y-.008,z+height*.16),
            (x+lean*.88,y+depth*.73-.014,z+height*.82),(x+lean*.35,y-.038,z+height*.39)]
    mesh(name+'_concha',verts2,[(0,1,3),(1,2,3),(2,0,3)],inside,parent)

def eyes(locx,locy,locz,r,eye,skin,pupil=None):
    for s in [-1,1]:
        ellipsoid('Orbital_brow',(s*(locx-r*.25),locy+.012,locz+.018),(r*1.25,r*.85,r*1.05),skin)
        ellipsoid('Eye',(s*locx,locy-.006,locz),(r*.65,r*.80,r*.65),eye,segments=16,rings=10)
        if pupil: ellipsoid('Pupil',(s*(locx+r*.18),locy-r*.48,locz),(r*.34,r*.42,r*.38),pupil,segments=12,rings=8)

def hoof(name,loc,scale,mat,parent):
    x,y,z=loc
    for side in [-1,1]:
        o=ellipsoid(name,(x+side*scale[0]*.20,y-.01,z),(scale[0]*.20,scale[1]*.82,scale[2]*.92),mat,parent,16,10)

def boar():
    global ROOT
    clear(); ROOT=empty('Boar')
    hide=material('Boar_Hide',(.19,.135,.089),.91,seed=27)
    dark=material('Boar_Bristle',(.065,.049,.035),.93,seed=28)
    muzzle=material('Boar_Leather',(.18,.13,.105),.89,seed=29)
    hoofmat=material('Boar_Hoof',(.066,.055,.046),.67,seed=30,pattern='horn')
    tusk=material('Boar_Ivory',(.61,.55,.41),.62,seed=31,pattern='horn')
    eyemat=material('Boar_Eye',(.015,.009,.006),.21,False)
    nostril=material('Boar_Nostril',(.012,.009,.007),.8,False)
    # Muscular shoulders rise above the compact rear; the belly tucks towards hips.
    loft('Ribcage',[ (0,.76,.73,.02,.03),(0,.61,.76,.22,.28),(0,.36,.8,.34,.35),
      (0,.02,.81,.39,.41),(0,-.29,.87,.38,.43),(0,-.55,.91,.31,.42),
      (0,-.72,.84,.23,.34),(0,-.83,.73,.16,.24)],hide)
    loft('Wedge_head',[(0,-.61,.83,.20,.28),(0,-.78,.80,.24,.28),(0,-.96,.70,.23,.25),
       (0,-1.14,.60,.18,.20),(0,-1.34,.52,.13,.135),(0,-1.49,.51,.125,.11)],hide,n=24)
    ellipsoid('Snout_plate',(0,-1.50,.51),(.132,.047,.105),muzzle)
    for s in [-1,1]:
        ellipsoid('Nostril',(s*.062,-1.54,.52),(.027,.012,.018),nostril,segments=12,rings=8)
        tube('Mouth_seam',[(s*.048,-1.46,.465),(s*.11,-1.31,.465),(s*.15,-1.13,.495)], [.007,.008,.004],nostril,n=6)
        tube('Lower_tusk',[(s*.155,-1.13,.47),(s*.215,-1.22,.48),(s*.248,-1.27,.55),(s*.238,-1.30,.64),(s*.21,-1.30,.68)], [.040,.032,.022,.013,.0015],tusk,n=12)
        tube('Upper_tusk',[(s*.165,-1.12,.58),(s*.215,-1.18,.57),(s*.22,-1.22,.53)], [.024,.017,.002],tusk,n=10)
        ear('Ear',(s*.18,-.80,.96),.22,.26,.05,hide,muzzle,lean=s*.07)
    eyes(.192,-.975,.77,.030,eyemat,hide)
    for s,side in [(-1,'L'),(1,'R')]:
        for front in [True,False]:
            y=-.43 if front else .44; x=s*(.24 if front else .23)
            g=empty('Leg_'+('F' if front else 'R')+side,(x,y,.76),ROOT)
            ellipsoid('Leg_socket',(x*.82,y,.78),(.14,.17,.17),hide,g,18,12)
            pts=[(x*.80,y,.80),(x,y+.014,.58),(x,y+(.035 if front else -.055),.38),
                (x,y+(.045 if front else .070),.22),(x,y+.02,.12)]
            tube('Anatomical_leg',pts,[.120,.105,.068,.045,.046],hide,g,n=14)
            hoof('Cloven_hoof',(x,y-.012,.065),(.13,.105,.072),hoofmat,g)
            ellipsoid('Dewclaw',(x,y+.075,.17),(.022,.028,.026),hoofmat,g,12,8)
    tail=empty('Tail',(0,.67,.87),ROOT)
    tube('Tail_curl',[(0,.67,.87),(.03,.82,.87),(.06,.95,.81),(.08,.99,.71),(.05,.96,.65)], [.030,.022,.016,.014,.006],hide,tail)
    # Actual tapered guard-hair silhouette along the ridge, varied rather than a sawtooth.
    for i in range(38):
        yy=-.69+i/37*1.2; zz=1.26 if yy<-.1 else 1.19-(yy+.1)*.24
        xx=random.uniform(-.08,.08)
        tube('Dorsal_bristle',[(xx,yy,zz-.055),(xx*.9,yy+.028,zz+.065),(xx*.8,yy+.06,zz+.09)], [.012,.008,.0008],dark,n=5)
    return ROOT

def dog():
    global ROOT
    clear(); ROOT=empty('Dog')
    black=material('Dog_Black_guardhair',(.062,.058,.052),.88,seed=37)
    tan=material('Dog_Tan_undercoat',(.35,.23,.105),.9,seed=38)
    inner=material('Dog_Ear_inner',(.19,.12,.105),.92,seed=39)
    leather=material('Dog_Nose',(.015,.017,.015),.47,False)
    eye=material('Dog_Amber_eye',(.18,.095,.028),.24,False)
    pupil=material('Dog_Pupil',(.004,.005,.004),.12,False)
    collar=material('Dog_Oxblood_leather',(.22,.025,.017),.73,seed=40)
    brass=material('Dog_Bell_brass',(.34,.24,.09),.35,False)
    brass.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.72
    loft('Athletic_torso',[(0,.57,.64,.035,.05),(0,.48,.68,.14,.22),(0,.25,.71,.17,.24),
          (0,.05,.69,.18,.22),(0,-.19,.70,.22,.29),(0,-.37,.74,.21,.30),(0,-.48,.80,.16,.22)],black)
    loft('Rising_neck',[(0,-.3,.80,.18,.20),(0,-.43,.90,.18,.22),(0,-.52,1.02,.15,.20),
           (0,-.60,1.08,.12,.15)],black,n=20)
    # Long shepherd-like skull and tapered muzzle. Chin is distinct from the nose bridge.
    loft('Canine_skull',[(0,-.49,1.08,.10,.12),(0,-.63,1.15,.145,.17),(0,-.78,1.13,.145,.15),
         (0,-.88,1.075,.106,.10),(0,-1.05,1.035,.073,.065)],black,n=24)
    loft('Tan_muzzle',[(0,-.76,1.015,.117,.066),(0,-.91,.985,.091,.056),(0,-1.06,1.0,.066,.044)],tan,n=20)
    ellipsoid('Wet_nose',(0,-1.07,1.04),(.066,.035,.046),leather)
    for s in [-1,1]:
        tube('Muzzle_lip',[(s*.035,-1.06,1.0),(s*.080,-.95,.985),(s*.114,-.82,1.0)],[.006,.006,.003],leather,n=6)
        ear('Pricked_ear',(s*.094,-.61,1.23),.14,.27,.06,black,inner,lean=s*.04)
        ellipsoid('Tan_eyebrow',(s*.082,-.822,1.185),(.036,.022,.018),tan,segments=16,rings=10)
        ellipsoid('Cheek_tan',(s*.098,-.77,1.04),(.040,.090,.050),tan,segments=18,rings=12)
    eyes(.104,-.828,1.138,.024,eye,black,pupil)
    # Breast patch follows the ribs instead of floating as a block.
    ellipsoid('Tan_breast',(0,-.465,.67),(.134,.045,.20),tan)
    for s,side in [(-1,'L'),(1,'R')]:
        for front in [True,False]:
            y=-.31 if front else .38; x=s*(.142 if front else .138)
            g=empty('Leg_'+('F' if front else 'R')+side,(x,y,.70),ROOT)
            ellipsoid('Leg_socket',(x*.76,y,.69),(.095,.12,.14) if front else (.11,.15,.16),black,g,18,12)
            if front:
                pts=[(x*.78,y,.72),(x,y-.005,.50),(x,y+.025,.31),(x,y+.018,.13)]
                radii=[.070,.062,.036,.027]
            else:
                pts=[(x*.75,y,.70),(x+s*.010,y-.075,.48),(x,y+.085,.27),(x,y+.070,.13)]
                radii=[.096,.076,.035,.025]
            tube('Leg_upper',pts,radii,black,g,n=14)
            tube('Tan_sock',[pts[-2],pts[-1],(x,pts[-1][1]-.02,.075)],[radii[-2]*1.04,.031,.036],tan,g,n=12)
            ellipsoid('Paw',(x,pts[-1][1]-.055,.058),(.054,.095,.048),tan,g,18,12)
            for toe in [-1,0,1]:
                ellipsoid('Toe',(x+toe*.027,pts[-1][1]-.125,.043),(.019,.028,.022),tan,g,12,8)
                tube('Claw',[(x+toe*.027,pts[-1][1]-.145,.046),(x+toe*.027,pts[-1][1]-.166,.029)],[.007,.002],leather,g,n=6)
    tail=empty('Tail',(0,.51,.79),ROOT)
    tube('Bushy_tail',[(0,.51,.79),(0,.68,.83),(.015,.84,.91),(.02,.98,1.00),(.01,1.08,1.04),(-.005,1.14,1.02)], [.044,.052,.050,.040,.024,.005],black,tail,n=16)
    # Collar is a flexible loop around the neck, with a hanging small solid bell.
    bpy.ops.mesh.primitive_torus_add(major_radius=.156,minor_radius=.018,major_segments=32,minor_segments=8,location=(0,-.49,.94),rotation=(math.pi/2-.55,0,0))
    ob=bpy.context.object; ob.name='Leather_collar'; finish(ob,collar)
    ellipsoid('Collar_bell',(0,-.650,.887),(.025,.022,.030),brass,segments=16,rings=10)
    return ROOT

def hare():
    global ROOT
    clear(); ROOT=empty('Hare')
    white=material('Hare_Winter_fur',(.76,.75,.70),.95,seed=47,pattern='white')
    grey=material('Hare_Grey_guardhair',(.49,.48,.43),.94,seed=48)
    earinner=material('Hare_Ear_inner',(.47,.32,.30),.95,seed=49)
    dark=material('Hare_Ear_tip',(.075,.068,.059),.89,seed=50)
    eye=material('Hare_Eye',(.009,.012,.012),.19,False)
    nose=material('Hare_Nose',(.21,.15,.14),.76,False)
    # Long snowshoe-hare body and large haunches, not a spherical cartoon rabbit.
    loft('Winter_body',[(0,.38,.30,.02,.025),(0,.26,.33,.19,.23),(0,.08,.32,.20,.22),
         (0,-.11,.32,.15,.19),(0,-.24,.36,.115,.16),(0,-.29,.43,.09,.12)],white,n=24)
    loft('Hare_skull',[(0,-.21,.43,.06,.08),(0,-.32,.47,.095,.11),(0,-.44,.45,.093,.09),
        (0,-.53,.40,.075,.06),(0,-.56,.39,.043,.034)],white,n=24)
    for s in [-1,1]:
        ellipsoid('Cheek',(s*.050,-.47,.397),(.040,.058,.038),white)
        ellipsoid('Eye',(s*.078,-.392,.488),(.017,.020,.021),eye,segments=16,rings=10)
        ear('Long_ear',(s*.046,-.295,.535),.078,.32,.075,white,earinner,lean=s*.038)
        for i in range(3):
            tube('Whisker',[(s*.05,-.54,.40),(s*(.12+i*.015),-.59+i*.028,.403+i*.007)], [.0015,.0005],grey,n=4)
    ellipsoid('Nose',(0,-.574,.405),(.020,.012,.014),nose,segments=12,rings=8)
    for s,side in [(-1,'L'),(1,'R')]:
        for front in [True,False]:
            x=s*(.072 if front else .135); y=-.18 if front else .18
            g=empty('Leg_'+('F' if front else 'R')+side,(x,y,.27),ROOT)
            if front:
                tube('Foreleg',[(x*.62,y,.27),(x,y+.012,.15),(x,y-.020,.052)],[.036,.026,.020],white,g,n=12)
                ellipsoid('Forepaw',(x,y-.048,.033),(.031,.074,.028),white,g,16,10)
            else:
                ellipsoid('Powerful_haunch',(x*.92,y,.23),(.105,.155,.165),white,g,20,14)
                tube('Rear_hock',[(x*.92,y,.22),(x,y+.12,.10),(x,y+.04,.04)],[.070,.035,.026],white,g,n=12)
                ellipsoid('Snowshoe_paw',(x,y-.04,.035),(.048,.138,.032),white,g,18,12)
    ellipsoid('Tail',(0,.40,.30),(.064,.090,.072),white)
    return ROOT

def feather(name,start,end,width,mat,parent=None,arch=.02,n=10):
    a=Vector(start); b=Vector(end); direction=(b-a).normalized()
    side=direction.cross(Vector((0,0,1)))
    if side.length<.1: side=Vector((1,0,0))
    side.normalize(); verts=[]; uv=[]
    for j in range(n+1):
        t=j/n; centre=a.lerp(b,t); centre.z+=math.sin(t*math.pi)*arch
        w=width*math.sin(t*math.pi)**.7+.001
        for q in [-1,0,1]:
            v=centre+side*w*q; v.z+=abs(q)*-.005
            verts.append(tuple(v)); uv.append(((q+1)/2,t))
    faces=[]
    for j in range(n):
        for k in range(2): faces.append((j*3+k,j*3+k+1,(j+1)*3+k+1,(j+1)*3+k))
    o=mesh(name,verts,faces,mat,parent,uv)
    return o

def pheasant():
    global ROOT
    clear(); ROOT=empty('Pheasant')
    chest=material('Pheasant_Copper',(.30,.14,.045),.84,seed=57,pattern='feather')
    wing=material('Pheasant_Barred_wing',(.31,.25,.15),.89,seed=58,pattern='feather')
    green=material('Pheasant_Head_iridescent',(.025,.12,.105),.5,seed=59,pattern='feather')
    tailmat=material('Pheasant_Tail_bars',(.28,.21,.11),.9,seed=60,pattern='feather')
    white=material('Pheasant_Neck_ring',(.70,.68,.58),.9,seed=61,pattern='white')
    red=material('Pheasant_Red_wattle',(.43,.027,.022),.89,seed=62)
    horn=material('Pheasant_Beak',(.36,.33,.22),.69,seed=63,pattern='horn')
    eye=material('Pheasant_Eye',(.02,.015,.005),.2,False)
    loft('Bird_torso',[(0,.34,.39,.025,.03),(0,.20,.41,.12,.16),(0,.02,.43,.16,.19),
       (0,-.14,.45,.14,.19),(0,-.23,.51,.09,.14)],chest,n=24)
    loft('Upright_neck',[(0,-.16,.50,.095,.10),(0,-.23,.61,.068,.12),(0,-.27,.72,.058,.085)],green,n=20)
    ellipsoid('Head',(0,-.30,.765),(.066,.092,.074),green)
    # The white neck ring sits flush around the sloping neck.
    bpy.ops.mesh.primitive_torus_add(major_radius=.062,minor_radius=.010,major_segments=28,minor_segments=8,location=(0,-.245,.668),rotation=(-.35,0,0))
    finish(bpy.context.object,white); bpy.context.object.name='White_neck_ring'
    for s in [-1,1]:
        ellipsoid('Red_eye_patch',(s*.055,-.316,.770),(.010,.044,.034),red,segments=20,rings=12)
        ellipsoid('Eye',(s*.064,-.335,.778),(.011,.013,.013),eye,segments=12,rings=8)
        ear('Ear_tuft',(s*.040,-.252,.805),.020,.062,.042,green,green,lean=s*.012)
        # Smooth sculpted folded wing hugging the flanks, tapering neatly toward the tail
        loft('Folded_wing',[(s*.09,-.12,.45,.042,.088),(s*.142,.02,.44,.048,.112),
            (s*.128,.17,.42,.038,.092),(s*.085,.32,.40,.020,.052),(s*.05,.44,.39,.008,.018)],wing,n=16,sub=1)
        for i in range(3):
            feather('Flight_feather',(s*.115,.08+i*.06,.41),(s*.06,.42+i*.06,.37-i*.01),.028,wing,arch=.012,n=8)
    # Slender slightly curved tail feathers; widest at mid-length, needle tips.
    tail=empty('Tail',(0,.25,.46),ROOT)
    for i in range(7):
        off=i-3
        feather('Long_barred_tail',(off*.014,.24,.45),(off*.032,1.12-abs(off)*.070,.54+abs(off)*.010),.030,tailmat,tail,arch=.035,n=16)
    tube('Upper_beak',[(0,-.37,.758),(0,-.435,.748),(0,-.461,.73)],[.025,.016,.001],horn,n=12)
    tube('Lower_beak',[(0,-.37,.737),(0,-.429,.728)],[.018,.001],horn,n=10)
    for s,side in [(-1,'L'),(1,'R')]:
        g=empty('Leg_F'+side,(s*.07,-.012,.35),ROOT)
        tube('Scaly_leg',[(s*.07,-.012,.35),(s*.076,.05,.20),(s*.078,-.008,.065)],[.026,.016,.012],horn,g,n=10)
        for t in [-1,0,1]:
            tube('Toe',[(s*.078,-.008,.065),(s*.078+t*.028,-.06,.038),(s*.078+t*.043,-.12+abs(t)*.025,.026)], [.011,.008,.001],horn,g,n=7)
        tube('Rear_toe',[(s*.078,-.008,.06),(s*.078,.065,.028)],[.009,.001],horn,g,n=7)
    return ROOT

def merge_meshes(root):
    # One mesh per animated pivot, with shared material slots; all pivots retained.
    for group in [root]+[o for o in root.children_recursive if o.type=='EMPTY']:
        children=[o for o in group.children if o.type=='MESH']
        if not children: continue
        bpy.ops.object.select_all(action='DESELECT')
        for o in children: o.select_set(True)
        bpy.context.view_layer.objects.active=children[0]
        bpy.ops.object.join(); bpy.context.object.name=group.name+'_Surface'

def point_at(obj,p): obj.rotation_euler=(Vector(p)-obj.location).to_track_quat('-Z','Y').to_euler()

def export_and_render(kind,root):
    merge_meshes(root)
    bpy.context.view_layer.update()
    objects=[root]+list(root.children_recursive)
    meshes=[o for o in objects if o.type=='MESH']
    mins=Vector((1e9,1e9,1e9)); maxs=-mins
    for o in meshes:
        for c in o.bound_box:
            v=o.matrix_world@Vector(c)
            for k in range(3): mins[k]=min(mins[k],v[k]); maxs[k]=max(maxs[k],v[k])
    for o in meshes: o.data.calc_loop_triangles()
    manifest[kind]={'triangles':sum(len(o.data.loop_triangles) for o in meshes),
      'meshes':len(meshes),'pivots':[o.name for o in objects if o.type=='EMPTY'],
      'dimensions_xyz_blender':list(maxs-mins),'min_z':mins.z,
      'materials':sorted(set(m.name for o in meshes for m in o.data.materials)),
      'source':f'blender-assets/rebuilt/animals-{kind}.blend','runtime':f'public/assets/models/{kind}.glb',
      'orientation':'Blender -Y forward / Z up; GLB +Z forward / Y up'}
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=str(OUT/f'{kind}.glb'),export_format='GLB',use_selection=True,
       export_yup=True,export_apply=True,export_materials='EXPORT',export_animations=False,export_image_format='WEBP',export_image_quality=88)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/f'animals-{kind}.blend'))
    # Ground, camera, and lighting are preview-only, deliberately excluded from assets.
    centre=(mins+maxs)*.5; span=max(maxs-mins)
    stage=material('Preview_ground',(.13,.15,.155),.95,False)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.004)); finish(bpy.context.object,stage,parent=None)
    sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=32
    sc.cycles.use_denoising=True
    sc.world.color=(.25,.25,.25)
    for name,loc,power,size in [('Key',(3,-4,6),850,5),('Rim',(-3,2,4),1000,4),('Fill',(-4,-2,2),450,4)]:
        light=bpy.data.lights.new(name,'AREA');light.energy=power;light.shape='DISK';light.size=size
        ob=bpy.data.objects.new(name,light);bpy.context.collection.objects.link(ob);ob.location=loc;point_at(ob,centre)
    cam=bpy.data.cameras.new('PreviewCamera'); ob=bpy.data.objects.new('PreviewCamera',cam)
    bpy.context.collection.objects.link(ob);sc.camera=ob
    cam.type='ORTHO';cam.ortho_scale=span*1.55
    sc.render.resolution_x=960;sc.render.resolution_y=800;sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    for suffix,direction in [('threequarter',(1.45,-2.2,.85)),('side',(2.5,-.15,.60))]:
        ob.location=centre+Vector(direction)*span;point_at(ob,centre)
        sc.render.filepath=str(SOURCE/f'animals-{kind}-{suffix}.png');bpy.ops.render.render(write_still=True)
    manifest[kind]['bytes']=(OUT/f'{kind}.glb').stat().st_size
    (SOURCE/'animals-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')

selected=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['boar','dog','hare','pheasant']
for name in selected:
    export_and_render(name,globals()[name]())
    print('ASSET_COMPLETE',name,json.dumps(manifest[name]))
print('ANIMAL_REBUILD_COMPLETE')

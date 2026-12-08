"""Reproducible production assets for Linhai 1983. Blender 5.x, no external add-ons.
Coordinates in helper calls use game coordinates: X right, Y up, Z forward.
Original assets are backed up once; all rendered textures are embedded in GLB.
"""
import bpy, math, random, json, shutil, sys
import numpy as np
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'blender-assets' / 'rebuilt'
TEX = OUT / 'structures-textures'
OUT.mkdir(parents=True, exist_ok=True)
TEX.mkdir(parents=True, exist_ok=True)
MODELS = ROOT / 'public/assets/models'
BACKUP = ROOT / 'blender-assets/pre-rebuild'
BACKUP.mkdir(parents=True, exist_ok=True)
for key in ['brick_house', 'tractor', 'bicycle']:
    src=MODELS / (key+'.glb'); dst=BACKUP / (key+'.glb')
    if src.exists() and not dst.exists(): shutil.copy2(src,dst)
random.seed(1983)
M={}

def image(name, data, color=True):
    h,w=data.shape[:2]
    img=bpy.data.images.new(name,width=w,height=h,alpha=True)
    if not color: img.colorspace_settings.name='Non-Color'
    rgba=np.ones((h,w,4),dtype=np.float32)
    if data.ndim==2: rgba[:,:,:3]=data[:,:,None]
    else: rgba[:,:,:3]=data
    img.pixels.foreach_set(rgba.ravel()); img.filepath_raw=str(TEX/(name+'.png'))
    img.file_format='PNG'; img.save(); img.pack()
    return img

def material(name,kind,base,rough=.8,metal=0,n=512):
    rng=np.random.default_rng(sum(map(ord,name)))
    yy,xx=np.mgrid[0:n,0:n].astype(float); u=xx/n;v=yy/n
    fine=rng.random((n,n)); cloud=np.zeros((n,n))
    for freq,amp in [(2,.40),(5,.24),(13,.12),(31,.07)]:
        cloud+=amp*np.sin(u*freq*6.283+rng.random()*6)*np.cos(v*(freq+1)*6.283+rng.random()*6)
    detail=(fine-.5)*.08+cloud*.12
    height=np.full((n,n),.5)+detail
    rgb=np.broadcast_to(np.array(base),(n,n,3)).copy()
    if kind=='brick':
        rows=16;cols=8
        row=np.floor(v*rows); bx=(u*cols+.5*(row%2))%1;by=(v*rows)%1
        mortar=(bx<.055)|(bx>.965)|(by<.07)|(by>.94)
        brickvar=np.sin(np.floor(u*cols+.5*(row%2))*88.1+row*71.7)*.095
        rgb*=1+brickvar[:,:,None]+cloud[:,:,None]*.13
        rgb[mortar]=np.array([.34,.32,.28]);height=np.where(mortar,.25,.65+detail)
        chips=(fine>.96)&((bx<.1)|(by<.12));rgb[chips]*=.74
    elif kind=='stone':
        bx=(u*4+.5*np.floor(v*5))%1;by=(v*5)%1
        mortar=(bx<.025)|(by<.035)
        rgb*=1+(cloud*.5+(fine-.5)*.2)[:,:,None]
        rgb[mortar]*=.45;height=np.where(mortar,.2,.6+cloud*.2+detail)
    elif kind=='wood':
        grain=np.sin(v*900+np.sin(u*24)*6+np.sin(v*71)*2)
        grain2=np.sin(v*2200+np.sin(u*35)*5)
        streak=(grain*.07+grain2*.025+cloud*.12)
        rgb*=1+streak[:,:,None]
        knots=np.sin(u*22+np.cos(v*15))*np.sin(v*27)
        rgb*=1-(np.maximum(knots-.65,0)*.4)[:,:,None]
        height=.5+streak*.55
    elif kind=='paint':
        pits=(fine>.982)&(cloud>.02)
        chips=(np.sin(u*78)*np.cos(v*57)+cloud*2>1.15)
        rgb*=1+(cloud*.15+(fine-.5)*.06)[:,:,None]
        rgb[chips]=np.array([.23,.14,.085]);rgb[pits]=np.array([.34,.25,.15])
        height=.5+detail*.25; height[chips]=.42
    elif kind=='rubber':
        rgb*=1+((fine-.5)*.16+cloud*.08)[:,:,None]
        height=.5+(fine-.5)*.08
    elif kind=='tile':
        rib=(.5+.5*np.cos(u*6.283*8))*.05
        rgb*=1+(cloud*.25+rib+(fine-.5)*.08)[:,:,None]
        height=.5+detail*.3+rib
    elif kind=='snow':
        rgb*=1+(cloud*.035+(fine-.5)*.025)[:,:,None]
        height=.5+(fine-.5)*.03+cloud*.04
    else: rgb*=1+detail[:,:,None]
    rgb=np.clip(rgb,0,1)
    albedo=image(name+'_color',rgb)
    dy,dx=np.gradient(height); normal=np.stack([-dx*12,-dy*12,np.ones_like(dx)],axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    normal=image(name+'_normal',normal*.5+.5,False)
    rm=image(name+'_rough',np.clip(rough+detail*.5,0,1),False)
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*base,1)
    nodes=m.node_tree.nodes;links=m.node_tree.links;bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
    for img,socket in [(albedo,'Base Color'),(rm,'Roughness')]:
        node=nodes.new('ShaderNodeTexImage');node.image=img;links.new(node.outputs['Color'],bs.inputs[socket])
    node=nodes.new('ShaderNodeTexImage');node.image=normal
    nm=nodes.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.45
    links.new(node.outputs['Color'],nm.inputs['Color']);links.new(nm.outputs['Normal'],bs.inputs['Normal'])
    M[name]=m;return m

def plain(name,color,rough=.6,metal=0,emission=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
    if emission:
        bs.inputs['Emission Color'].default_value=(*color,1);bs.inputs['Emission Strength'].default_value=emission
    M[name]=m;return m

def P(p): return Vector((p[0],-p[2],p[1]))
def clear():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
def group(name,pos=(0,0,0)):
    o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.location=P(pos);return o
def parent(o,g):
    if g:
        bpy.context.view_layer.update()
        mat=o.matrix_world.copy();o.parent=g;o.matrix_world=mat
    return o
def apply(o,mat,par=None,bevel=0,smooth=False):
    o.data.materials.append(mat)
    if bevel:
        mod=o.modifiers.new('Soft worn edges','BEVEL');mod.width=bevel;mod.segments=2
        bpy.context.view_layer.objects.active=o
        bpy.ops.object.modifier_apply(modifier=mod.name)
        norm=o.modifiers.new('Corner weighted normals','WEIGHTED_NORMAL');norm.keep_sharp=True
        bpy.ops.object.modifier_apply(modifier=norm.name)
    if smooth:
        for f in o.data.polygons:f.use_smooth=True
    return parent(o,par)
def box(name,pos,size,mat,par=None,bevel=.01,uvscale=1):
    bpy.ops.mesh.primitive_cube_add(size=1,location=P(pos));o=bpy.context.object;o.name=name
    o.dimensions=(size[0],size[2],size[1]);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    uv=o.data.uv_layers.active
    for face in o.data.polygons:
        a=max(range(3),key=lambda i:abs(face.normal[i]));axes=[i for i in range(3) if i!=a]
        for li in face.loop_indices:
            co=o.data.vertices[o.data.loops[li].vertex_index].co
            uv.data[li].uv=(co[axes[0]]/uvscale,co[axes[1]]/uvscale)
    return apply(o,mat,par,bevel)
def sphere(name,pos,scale,mat,par=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=1,location=P(pos));o=bpy.context.object;o.name=name
    o.scale=(scale[0],scale[2],scale[1]);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return apply(o,mat,par,0,True)
def cyl(name,a,b,r,mat,par=None,r2=None,vertices=16):
    a=P(a);b=P(b);v=b-a
    bpy.ops.mesh.primitive_cone_add(vertices=vertices,radius1=r,radius2=r if r2 is None else r2,depth=v.length,location=(a+b)/2)
    o=bpy.context.object;o.name=name;o.rotation_euler=v.to_track_quat('Z','Y').to_euler()
    return apply(o,mat,par,0,True)
def torus(name,pos,major,minor,mat,par=None,axis='X',sx=1):
    bpy.ops.mesh.primitive_torus_add(major_segments=40,minor_segments=12,location=P(pos),major_radius=major,minor_radius=minor)
    o=bpy.context.object;o.name=name
    if axis=='X':o.rotation_euler[1]=math.pi/2
    elif axis=='Z':o.rotation_euler[0]=math.pi/2
    o.scale[2]=sx
    return apply(o,mat,par,0,True)
def mesh(name,verts,faces,mat,par=None):
    data=bpy.data.meshes.new(name);data.from_pydata([P(v) for v in verts],[],faces);data.update()
    o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o)
    uv=data.uv_layers.new()
    for f in data.polygons:
        axes=[i for i in range(3) if i!=max(range(3),key=lambda j:abs(f.normal[j]))]
        for li in f.loop_indices:
            co=data.vertices[data.loops[li].vertex_index].co;uv.data[li].uv=(co[axes[0]]/2,co[axes[1]]/2)
    return apply(o,mat,par)

def merge_meshes():
    buckets={}
    for o in list(bpy.context.scene.objects):
        if o.type=='MESH':buckets.setdefault((o.parent,o.data.materials[0]),[]).append(o)
    for (par,mat),objects in buckets.items():
        if not objects:continue
        bpy.ops.object.select_all(action='DESELECT')
        for o in objects:o.select_set(True)
        bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.join()
        bpy.context.object.name=(par.name+'_' if par else '')+mat.name

def studio(key,target,size):
    scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=24
    scene.render.resolution_x=1200;scene.render.resolution_y=900;scene.render.resolution_percentage=100
    scene.world.use_nodes=True;scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.22,.28,.34,1)
    scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.4
    scene.view_settings.view_transform='AgX'
    ground=box('STUDIO_FLOOR',(0,-.065,0),(100,.1,100),M['StudioFloor'],bevel=0)
    for name,pos,power,color,area in [('Key',(size*.7,size*1.3,size*.8),1800*(size/5)**2,(1,.85,.67),size*.9),('Fill',(-size,size*.6,size*.3),1000*(size/5)**2,(.69,.81,1),size),('Rim',(size*.2,size,-size),2200*(size/5)**2,(1,.93,.8),size*.6)]:
        data=bpy.data.lights.new(name,'AREA');data.energy=power;data.color=color;data.shape='DISK';data.size=area
        o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=P(pos);o.rotation_euler=(P(target)-o.location).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.cameras.new('Preview');cam=bpy.data.objects.new('Preview',data);scene.collection.objects.link(cam)
    scene.camera=cam;cam.location=P((size*.83,size*.60,size*.96));cam.rotation_euler=(P(target)-cam.location).to_track_quat('-Z','Y').to_euler();data.type='ORTHO';data.ortho_scale=size*1.35
    scene.render.filepath=str(OUT/f'structures-{key}-preview.png');bpy.ops.render.render(write_still=True)
    for o in list(scene.objects):
        if o==ground or o.type in ['LIGHT','CAMERA']:bpy.data.objects.remove(o,do_unlink=True)

MANIFEST=[]
def save(key,target,size):
    merge_meshes()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f'structures-{key}.blend'),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(MODELS/(key+'.glb')),export_format='GLB',export_yup=True,export_apply=True,export_cameras=False,export_lights=False,export_image_format='WEBP',export_image_quality=88)
    meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
    pts=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
    record={'asset':key,'triangles':sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes),'meshes':len(meshes),'materials':len(set(m for o in meshes for m in o.data.materials)),'bounds_blender':[[round(min(p[i] for p in pts),3),round(max(p[i] for p in pts),3)] for i in range(3)],'pivots':[o.name for o in bpy.context.scene.objects if o.type=='EMPTY'],'glb_bytes':(MODELS/(key+'.glb')).stat().st_size}
    MANIFEST.append(record);print('ASSET_RESULT',json.dumps(record))
    studio(key,target,size)

def house():
    clear();r=group('Brick_House_1983'); brick=M['FiredRedBrick'];stone=M['Granite'];wood=M['WeatheredWood'];snow=M['SettledSnow'];tile=M['SlateTile'];green=M['GreenPaint'];red=M['OxidePaint'];iron=M['DarkIron']
    box('Stone footing',(0,.25,0),(11.85,.5,8.05),stone,r,.06,2)
    box('Brick walls',(0,2.08,0),(11.4,3.16,7.6),brick,r,.025,2)
    # Triangular gables. Front is +Z; roof ridge runs across X.
    verts=[(-5.7,3.66,-3.8),(-5.7,3.66,3.8),(-5.7,5.45,0),(5.7,3.66,-3.8),(5.7,3.66,3.8),(5.7,5.45,0)]
    mesh('Gabled brick',verts,[(0,2,1),(3,4,5),(0,3,5,2),(1,2,5,4)],brick,r)
    # Exposed structural rafters & weatherboards.
    for z in [-3.98,3.98]:box('Eave timber',(0,3.64,z),(12.28,.18,.18),wood,r,.02,1)
    for side in [-1,1]:
        mesh('Slate roof',[( -6.18,3.76,side*4.35),(6.18,3.76,side*4.35),(6.18,5.59,0),(-6.18,5.59,0)],[(0,1,2,3)] if side>0 else [(3,2,1,0)],tile,r)
        for x in np.linspace(-6.12,6.12,42):
            cyl('Clay pan ridge',(x,3.81,side*4.32),(x,5.63,0),.058,tile,r,vertices=8)
        # Slightly broken snow margins let roof tile geometry remain visible.
        verts=[]
        for i,x in enumerate(np.linspace(-6.17,6.17,42)):
            edge=4.02+random.uniform(-.13,.14)
            verts.extend([(x,3.93+(4.02-edge)*.42,side*edge),(x,5.74,0)])
        mesh('Uneven snow sheet',verts,[(i*2,i*2+2,i*2+3,i*2+1) if side>0 else (i*2+1,i*2+3,i*2+2,i*2) for i in range(41)],snow,r)
    cyl('Snow ridge',(-6.2,5.72,0),(6.2,5.72,0),.12,snow,r,vertices=12)
    for x in [-6.03,6.03]:
        cyl('Bargeboard',(x,3.72,4.28),(x,5.55,0),.08,wood,r)
        cyl('Bargeboard',(x,3.72,-4.28),(x,5.55,0),.08,wood,r)
    # Inset window assemblies, charcoal glass, visible pane division.
    for x in [-3.6,3.6]:
        box('Window recess',(x,2.15,3.818),(2.15,1.55,.035),iron,r,.015)
        box('Weathered window',(x,2.15,3.86),(2.02,1.42,.08),green,r,.025)
        box('Window glass',(x,2.15,3.91),(1.78,1.18,.02),M['OldGlass'],r,.005)
        for dx in [-.88,0,.88]:box('Window stile',(x+dx,2.15,3.95),(.055,1.3,.07),wood,r,.005)
        for y in [1.54,2.15,2.76]:box('Window rail',(x,y,3.95),(1.83,.052,.07),wood,r,.005)
        box('Stone sill',(x,1.41,3.98),(2.25,.15,.38),stone,r,.025,1)
        box('Sill snow',(x,1.50,4.0),(2.18,.05,.35),snow,r,.018)
        for dx in [-1.27,1.27]:
            box('Shutter',(x+dx,2.15,3.88),(.37,1.46,.1),green,r,.015)
            for y in np.linspace(1.51,2.78,10):box('Shutter slats',(x+dx,y,3.95),(.33,.07,.055),green,r,.006)
    # Old double timber door with frame, raised panels and paired handles.
    box('Door recess',(0,1.68,3.83),(1.80,2.4,.09),iron,r,.01)
    for dx in [-.43,.43]:
        box('Red timber door',(dx,1.68,3.93),(.81,2.29,.16),red,r,.025,1)
        for y in [1.08,2.1]:box('Door panel',(dx,y,4.025),(.62,.78,.06),wood,r,.018,.7)
        torus('Door iron ring',(dx*.48,1.65,4.08),.07,.012,iron,r,'Z')
    for x in [-.94,.94]:box('Door frame',(x,1.73,3.99),(.14,2.5,.21),wood,r,.014)
    box('Door lintel',(0,3.0,3.97),(2.02,.18,.23),wood,r,.016)
    for x in [-1.11,1.11]:box('Faded spring scroll',(x,1.88,3.84),(.14,1.93,.014),red,r,.001)
    box('Doorstep',(0,.22,4.25),(2.5,.43,.9),stone,r,.035,1)
    box('Doorstep lower',(0,.09,4.83),(2.8,.18,.55),stone,r,.025,1)
    for x in [-1.47,1.47]:
        cyl('Canopy post',(x,.48,4.8),(x,3.42,4.8),.075,wood,r,vertices=12)
        box('Post footing',(x,.52,4.8),(.25,.25,.25),stone,r,.018)
        cyl('Canopy strut',(x,2.8,4.8),(x,3.3,4.2),.055,wood,r)
    box('Porch canopy',(0,3.36,4.31),(3.5,.15,1.53),wood,r,.018)
    box('Porch snow',(0,3.49,4.31),(3.55,.16,1.55),snow,r,.06)
    for x in [-1.18,1.18]:
        cyl('Lantern cord',(x,3.32,4.8),(x,3.07,4.8),.009,iron,r)
        sphere('Cloth lantern',(x,2.81,4.8),(.19,.28,.19),M['LanternCloth'],r)
        for y in [2.55,3.06]:cyl('Lantern rim',(x,y-.025,4.8),(x,y+.025,4.8),.12,M['Brass'],r)
        cyl('Lantern tassel',(x,2.56,4.8),(x,2.34,4.8),.023,red,r)
    # Domestic detail: chimney with soot, stacked timber, rain barrel, snow drips.
    box('Chimney',(3.9,5.5,-1.6),(.72,2.65,.76),brick,r,.018,2)
    box('Chimney crown',(3.9,6.84,-1.6),(.92,.18,.94),stone,r,.035)
    box('Soot opening',(3.9,6.94,-1.6),(.53,.035,.54),iron,r,.006)
    for k in range(22):
        x=random.uniform(-6,6)
        cyl('Icicle',(x,3.80,4.26),(x,3.80-random.uniform(.10,.38),4.26),.025,M['OldIce'],r,r2=.002,vertices=5)
    for layer in range(4):
        for j in range(5-layer//2):
            x=6.0+layer*.02;y=.2+layer*.24;z=-2.2+j*.28
            cyl('Split firewood',(x,y,z),(x+.65,y,z),.12,wood,r,vertices=8)
    box('Woodpile snow',(6.25,1.12,-1.62),(.9,.12,1.42),snow,r,.06)
    save('brick_house',(0,2.8,0),14)

def wheel(name,x,y,z,r,width,par,drive=False):
    g=group(name,(x,y,z));parent(g,par)
    rubber=M['AgedRubber'];iron=M['DarkIron'];green=M['GreenPaint'];brass=M['Brass']
    torus('Tire carcass',(x,y,z),r*.77,r*.23,rubber,g,'X',width/(r*.46))
    cyl('Pressed rim',(x-width*.4,y,z),(x+width*.4,y,z),r*.55,green,g,vertices=32)
    for side in [-1,1]:
        torus('Rim lip',(x+side*width*.43,y,z),r*.48,.024,iron,g,'X')
        cyl('Axle hub',(x+side*width*.48,y,z),(x+side*(width*.48+.06),y,z),r*.17,iron,g,vertices=16)
        for i in range(6):
            a=i*math.tau/6;cy=y+math.sin(a)*r*.3;cz=z+math.cos(a)*r*.3
            cyl('Wheel bolt',(x+side*width*.44,cy,cz),(x+side*(width*.44+.025),cy,cz),.021,brass,g,vertices=6)
    if drive:
        for i in range(20):
            a=i*math.tau/20
            for side in [-1,1]:
                o=box('Herringbone tread',(x+side*width*.23,y+math.sin(a)*r*.985,z+math.cos(a)*r*.985),(width*.58,.065,.10),rubber,None,.008)
                o.rotation_euler=(a,0,side*.48);parent(o,g)
    else:
        for i in range(30):
            a=i*math.tau/30;o=box('Tread block',(x,y+math.sin(a)*r*.99,z+math.cos(a)*r*.99),(width*.86,.037,.085),rubber,None,.005)
            o.rotation_euler[0]=a;parent(o,g)
    return g

def tractor():
    clear();r=group('Tractor_1983');green=M['GreenPaint'];red=M['OxidePaint'];iron=M['DarkIron'];wood=M['WeatheredWood'];steel=M['Steel'];rubber=M['AgedRubber'];brass=M['Brass']
    # Real single axle power unit and articulated timber trailer.
    box('Engine bed',(0,.66,.95),(.67,.16,1.34),iron,r,.025)
    box('Cast diesel engine',(0,1.05,1.06),(.68,.64,.92),green,r,.055,.7)
    box('Rounded fuel tank',(0,1.49,1.13),(.76,.27,.72),red,r,.07,.6)
    cyl('Fuel cap',(0,1.63,1.13),(0,1.69,1.13),.075,brass,r,vertices=20)
    box('Radiator recess',(0,1.08,1.535),(.54,.45,.035),iron,r,.025)
    for x in np.linspace(-.24,.24,11):box('Radiator fin',(x,1.08,1.56),(.014,.41,.026),steel,r,.004)
    for y in [.91,1.23]:box('Radiator brace',(0,y,1.59),(.54,.026,.025),green,r,.006)
    # Side louvres and injection details.
    for side in [-1,1]:
        for z in np.linspace(.78,1.37,8):box('Vent gill',(side*.353,1.23,z),(.024,.13,.035),iron,r,.004)
        for z in [.77,1.39]:cyl('Cylinder stud',(side*.37,.88,z),(side*.37,1.11,z),.019,steel,r,vertices=8)
    cyl('Axle',(-.76,.62,1.16),(.76,.62,1.16),.10,iron,r,vertices=20)
    wheel('Wheel_FL',-.74,.62,1.16,.60,.32,r,True);wheel('Wheel_FR',.74,.62,1.16,.60,.32,r,True)
    # Belt/flywheel outline in the left plane.
    cyl('Flywheel',(-.39,1.04,.9),(-.45,1.04,.9),.30,iron,r,vertices=40)
    torus('Flywheel rim',(-.47,1.04,.9),.27,.027,steel,r,'X')
    cyl('Belt pulley',(-.40,.81,.44),(-.47,.81,.44),.13,iron,r,vertices=28)
    cyl('Upper drive belt',(-.48,1.31,.9),(-.48,.94,.44),.025,rubber,r)
    cyl('Lower drive belt',(-.48,.76,.9),(-.48,.68,.44),.025,rubber,r)
    cyl('Exhaust elbow',(.25,1.3,1.04),(.28,1.57,1.04),.044,iron,r)
    cyl('Exhaust stack',(.28,1.57,1.04),(.28,2.20,1.04),.038,iron,r)
    cyl('Exhaust muffler',(.28,1.55,1.04),(.28,1.96,1.04),.073,iron,r)
    box('Rain flap',(.28,2.235,1.04),(.13,.018,.12),steel,r,.006)
    cyl('Headlamp shell',(0,1.43,1.48),(0,1.43,1.73),.13,green,r,vertices=32)
    cyl('Headlamp lens',(0,1.43,1.735),(0,1.43,1.75),.112,M['LampGlass'],r,vertices=32)
    torus('Lamp surround',(0,1.43,1.745),.119,.013,steel,r,'Z')
    # Tubular handles with control cables.
    for side in [-1,1]:
        cyl('Handle stem',(side*.22,1.08,.66),(side*.38,1.46,-.28),.035,green,r)
        cyl('Handle grip',(side*.38,1.46,-.28),(side*.42,1.46,-.53),.048,rubber,r)
        cyl('Clutch lever',(side*.40,1.38,-.24),(side*.46,1.38,-.48),.014,steel,r)
        cyl('Bowden cable',(side*.34,1.39,-.13),(side*.27,.98,.62),.009,iron,r)
    cyl('Gear lever',(.13,.8,.46),(.18,1.3,-.1),.018,steel,r)
    sphere('Gear knob',(.18,1.30,-.1),(.045,.045,.045),rubber,r)
    # Trailer chassis, hitch, seat and weathered floorboards.
    cyl('Hitch',(0,.55,.35),(0,.55,-.77),.065,iron,r)
    for side in [-1,1]:box('Trailer chassis',(side*.57,.61,-1.30),(.10,.15,2.03),iron,r,.016)
    for z in [-.6,-1.35,-2.10]:box('Trailer crossmember',(0,.64,z),(1.49,.09,.09),iron,r,.01)
    cyl('Trailer axle',(-.88,.48,-1.38),(.88,.48,-1.38),.085,iron,r)
    wheel('Wheel_RL',-.84,.48,-1.38,.46,.25,r);wheel('Wheel_RR',.84,.48,-1.38,.46,.25,r)
    for x in np.linspace(-.64,.64,8):box('Bed planks',(x,.76,-1.34),(.17,.095,1.90),wood,r,.012,.65)
    for side in [-1,1]:
        for y in [.93,1.16,1.39]:box('Side planks',(side*.755,y,-1.34),(.075,.18,1.98),wood,r,.012,.6)
        for z in [-.34,-1.32,-2.31]:
            box('Trailer iron upright',(side*.80,1.13,z),(.05,.91,.07),green,r,.009)
            for y in [.95,1.39]:cyl('Carriage bolt',(side*.828,y,z),(side*.845,y,z),.024,iron,r,vertices=8)
    for z in [-.34,-2.31]:
        for y in [.93,1.16,1.39]:box('End boards',(0,y,z),(1.51,.18,.075),wood,r,.012,.6)
    for x in [-.55,.55]:box('Tailgate strap',(x,1.13,-2.36),(.075,.66,.03),green,r,.005)
    box('Seat bracket',(0,.91,-.43),(.45,.24,.14),iron,r,.018)
    box('Worn saddle',(0,1.105,-.43),(.48,.12,.30),rubber,r,.06)
    for x in [-.52,.52]:box('Rear reflector',(x,1.13,-2.38),(.10,.07,.02),M['Reflector'],r,.012)
    save('tractor',(0,.9,0),4.7)

def bicycle():
    clear();r=group('Bicycle_1983');iron=M['DarkIron'];steel=M['Steel'];rubber=M['AgedRubber'];black=M['BlackEnamel'];wood=M['WeatheredWood']
    # 28-inch utility bicycle. Front +Z, wheel centers 1.18m apart.
    for name,z in [('Wheel_F',.66),('Wheel_R',-.62)]:
        g=group(name,(0,.355,z));parent(g,r)
        torus('28 inch tire',(0,.355,z),.325,.030,rubber,g,'X')
        torus('Steel rim',(0,.355,z),.295,.011,steel,g,'X')
        cyl('Wheel hub',(-.055,.355,z),(.055,.355,z),.027,steel,g,vertices=16)
        for i in range(32):
            a=i*math.tau/32
            cyl('Tension spoke',(-.025 if i%2 else .025,.355,z),((-.004 if i%2 else .004),.355+math.sin(a)*.294,z+math.cos(a)*.294),.0019,steel,g,vertices=4)
    rear=(0,.355,-.62);crank=(0,.33,-.12);seat=(0,.90,-.30);head=(0,.92,.43);lowhead=(0,.69,.48)
    for a,b in [(crank,seat),(seat,head),(head,lowhead),(lowhead,crank)]:cyl('Enamel frame tube',a,b,.020,black,r,vertices=16)
    for x in [-.055,.055]:
        cyl('Chainstay',(x,.355,-.62),crank,.013,black,r)
        cyl('Seatstay',(x,.355,-.62),seat,.012,black,r)
        cyl('Fork blade',(x,.355,.66),(x,.69,.48),.014,black,r)
    cyl('Seatpost',(0,.85,-.30),(0,1.03,-.34),.018,steel,r)
    sphere('Leather saddle',(0,1.07,-.37),(.12,.045,.17),rubber,r)
    for x in [-.06,.06]:torus('Saddle spring',(x,1.02,-.45),.026,.008,steel,r,'Y')
    cyl('Steering stem',(0,.92,.43),(0,1.15,.37),.018,steel,r)
    cyl('Handlebar',( -.29,1.15,.30),(.29,1.15,.30),.014,steel,r)
    for side in [-1,1]:
        cyl('Swept handlebar',(side*.29,1.15,.30),(side*.29,1.15,.17),.015,steel,r)
        cyl('Rubber grip',(side*.29,1.15,.17),(side*.29,1.15,.045),.023,rubber,r)
        cyl('Brake lever',(side*.25,1.10,.22),(side*.25,1.10,.09),.008,steel,r)
        cyl('Brake cable',(side*.20,1.12,.25),(side*.05,.65,.52),.004,iron,r,vertices=6)
    cyl('Bell base',(.15,1.15,.30),(.15,1.18,.30),.035,steel,r)
    sphere('Bell dome',(.15,1.19,.30),(.04,.025,.04),steel,r)
    cyl('Chain crank',(-.12,.33,-.12),(.12,.33,-.12),.023,steel,r)
    cyl('Chainwheel',(.065,.33,-.12),(.075,.33,-.12),.115,steel,r,vertices=32)
    box('Chain guard',(.088,.35,-.36),(.025,.13,.58),black,r,.04)
    for side in [-1,1]:
        y=.33+side*.11;z=-.12+side*.06
        cyl('Crank arm',(side*.12,.33,-.12),(side*.12,y,z),.014,steel,r)
        box('Pedal',(side*.18,y,z),(.13,.034,.075),rubber,r,.01)
    for z in [-.62,.66]:
        # Sheet metal fender arch with clearance over tyre.
        for i in range(20):
            a=math.pi*.08+i*(math.pi*.84/20);b=math.pi*.08+(i+1)*(math.pi*.84/20)
            cyl('Mudguard edge',(-.04,.355+math.sin(a)*.385,z+math.cos(a)*.385),(-.04,.355+math.sin(b)*.385,z+math.cos(b)*.385),.013,black,r,vertices=6)
            cyl('Mudguard edge',(.04,.355+math.sin(a)*.385,z+math.cos(a)*.385),(.04,.355+math.sin(b)*.385,z+math.cos(b)*.385),.013,black,r,vertices=6)
            mesh('Mudguard sheet',[(-.04,.355+math.sin(a)*.385,z+math.cos(a)*.385),(.04,.355+math.sin(a)*.385,z+math.cos(a)*.385),(.04,.355+math.sin(b)*.385,z+math.cos(b)*.385),(-.04,.355+math.sin(b)*.385,z+math.cos(b)*.385)],[(0,1,2,3)],black,r)
    for x in [-.11,.11]:
        cyl('Rear rack',(x,.81,-.37),(x,.81,-.95),.008,iron,r)
        cyl('Rack stay',(x,.80,-.9),(x,.355,-.62),.007,iron,r)
    for z in np.linspace(-.38,-.92,7):cyl('Rack crossbar',(-.11,.81,z),(.11,.81,z),.006,iron,r)
    cyl('Headlamp',(0,.99,.51),(0,.99,.61),.047,steel,r,vertices=20)
    cyl('Headlamp lens',(0,.99,.613),(0,.99,.62),.039,M['LampGlass'],r,vertices=20)
    cyl('Kickstand',(-.07,.32,-.13),(-.24,.03,-.27),.009,steel,r)
    save('bicycle',(0,.65,0),2.3)

def main():
    material('FiredRedBrick','brick',(.48,.24,.16),.91,n=1024)
    material('Granite','stone',(.37,.38,.35),.92)
    material('WeatheredWood','wood',(.36,.25,.15),.82)
    material('GreenPaint','paint',(.20,.26,.17),.52,.35)
    material('OxidePaint','paint',(.39,.095,.055),.54,.25)
    material('BlackEnamel','paint',(.035,.05,.047),.38,.50)
    material('DarkIron','metal',(.075,.082,.078),.62,.72)
    material('Steel','metal',(.42,.46,.46),.29,.85)
    material('AgedRubber','rubber',(.035,.039,.036),.86)
    material('SlateTile','tile',(.12,.15,.16),.85)
    material('SettledSnow','snow',(.87,.91,.94),.92)
    plain('Brass',(.43,.29,.12),.36,.7)
    plain('OldGlass',(.19,.27,.26),.19,.12)
    plain('OldIce',(.55,.68,.73),.16,.0)
    plain('LampGlass',(.84,.70,.43),.2,0,.6)
    plain('LanternCloth',(.40,.033,.022),.85,0,.12)
    plain('Reflector',(.5,.015,.007),.23)
    plain('StudioFloor',(.20,.23,.25),.88)
    requested=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['house','tractor','bicycle']
    for key in requested:{'house':house,'tractor':tractor,'bicycle':bicycle}[key]()
    (OUT/'structures-manifest.json').write_text(json.dumps(MANIFEST,indent=2),encoding='utf8')
if __name__=='__main__':main()

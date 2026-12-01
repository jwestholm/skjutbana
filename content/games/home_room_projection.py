"""Room coordinates through the engine's calibrated range projection.

Room authoring uses Blender XYZ (Z up, positive Y into the room). The player
looks horizontally through the opening; fictional depth never changes shot XY.
"""
import numpy as np
import pygame
from src.engine.range_projection import (RangeProjectionGeometry,
    projected_lateral_offset_px,projected_target_height_px)
from src.engine.settings import load_range_projection_settings

def calibration():
    s=load_range_projection_settings()
    return RangeProjectionGeometry(**{k:float(s[k]) for k in (
        'wall_distance_m','viewport_physical_width_cm','viewport_physical_height_cm','viewport_bottom_world_cm')})

def eye_height(geometry):
    return (geometry.viewport_bottom_world_cm+geometry.viewport_physical_height_cm/2)/100.

def project(point,distance,size,geometry):
    x,y,z=point;depth=max(.1,float(distance)+float(y));viewport=pygame.Rect((0,0),size)
    px=size[0]/2+projected_lateral_offset_px(x,depth,viewport,geometry)
    py=size[1]/2-projected_target_height_px((z-eye_height(geometry))*100,depth,viewport,geometry)
    ppm_x=projected_lateral_offset_px(1.,depth,viewport,geometry)
    ppm_y=projected_target_height_px(100.,depth,viewport,geometry)
    return px,py,ppm_x,ppm_y,depth

def reproject_plate(image,depth,reference,distance,size,geometry,*,return_depth=False):
    """Reproject the authored static room using its actual per-pixel depth.

    This keeps furniture aligned when calibration changes. No detector geometry
    or evidence is read. Small disocclusion gaps are presentation-only inpaint.
    """
    import cv2
    h,w=depth.shape;yy,xx=np.mgrid[:h,:w]
    valid=np.isfinite(depth)&(depth>.1)
    ref=RangeProjectionGeometry(**reference['geometry'])
    fx=w*ref.wall_distance_m/(ref.viewport_physical_width_cm/100)
    fy=h*ref.wall_distance_m/(ref.viewport_physical_height_cm/100)
    world_x=(xx+.5-w/2)*depth/fx
    world_z=eye_height(ref)-(yy+.5-h/2)*depth/fy
    z=depth-reference['distance_m']+distance
    with np.errstate(invalid='ignore',divide='ignore'):
        nx=size[0]/2+world_x/z*size[0]*geometry.wall_distance_m/(geometry.viewport_physical_width_cm/100)
        ny=size[1]/2-(world_z-eye_height(geometry))/z*size[1]*geometry.wall_distance_m/(geometry.viewport_physical_height_cm/100)
    valid&=np.isfinite(nx)&np.isfinite(ny)&(z>.1)
    sx=np.rint(np.where(valid,nx,0)-.5).astype(int);sy=np.rint(np.where(valid,ny,0)-.5).astype(int)
    valid&=(sx>=0)&(sx<size[0])&(sy>=0)&(sy<size[1])
    source=np.asarray(image);out=np.full((size[1],size[0],3),(225,230,226),dtype='uint8')
    # Far first, nearest wins when several samples land on a destination pixel.
    order=np.argsort(z[valid])[::-1];ix=sx[valid][order];iy=sy[valid][order]
    out[iy,ix]=source[:,:,:3][valid][order]
    out_depth=np.full((size[1],size[0]),np.inf,dtype='f4');out_depth[iy,ix]=z[valid][order]
    mask=np.ones(out.shape[:2],'uint8')*255;mask[iy,ix]=0
    if len(ix):
        envelope=np.zeros_like(mask)
        hull=cv2.convexHull(np.column_stack((ix,iy)).astype('int32'))
        cv2.fillConvexPoly(envelope,hull,255)
        holes=mask&envelope
        if holes.any():out=cv2.inpaint(out,holes,3,cv2.INPAINT_TELEA)
    surface=pygame.image.frombuffer(out.tobytes(),size,'RGB').copy()
    return (surface,out_depth) if return_depth else surface

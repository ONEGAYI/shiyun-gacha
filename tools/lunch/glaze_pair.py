"""A/B 共用一片金叶、开场、落桌与食器，差别只有走出青花的方式。"""
import importlib
import math

import numpy as np
from PIL import Image

import glaze


def landing(im, t):
    # 承接出画速度 (320,320)：气流把叶子托起一点，落桌后再被碗足颠起。
    u = min(1., max(0., (t-6.)/.42))
    q = 1-(1-u)**2
    lift = 24*math.sin(math.pi*u)**2
    j = max(0., t-6.43)
    rebound = math.sin(17*j)*math.exp(-6*j)
    x = 346+67*q+22*u*u*(3-2*u)+14*glaze.ease(t,6.43,6.76)
    y = 733+67*q+112*u*u*(3.-2.*u)-lift-27*max(0.,rebound)
    width = 54-19*q+7*math.sin(math.pi*u)**2
    angle = -16+202*u*u*(3-2*u)+27*rebound
    roll = .78-.53*math.sin(math.pi*u)**2-.23*rebound
    push = glaze.ease(t, 6.72, 8.4)
    glaze.draw_petal(im, x-121*push, y-6*push, width*(1.+.25*push), angle, roll,
                     shadow=.3+.6*q-.28*max(0.,rebound))


def camera(name):
    from porcelain_in import render as entry
    depart = importlib.import_module(name).render
    start = {'return_glaze':4., 'through_window':3.10}[name]

    def render(t, studio):
        if t < 2.5:
            return entry(t, studio)
        if t < start:
            im = glaze.canal(t)
            glaze.wake(im, t)
            glaze.petal(im, t)
            return im
        if t <= 6.:
            im = depart(t, studio)
        else:
            im = studio.lunch_table(t)
            landing(im,t)
        return im

    return render


def exposure(render, t, studio):
    """只给高速段开快门。各次采样都重建三维位置、遮挡和光照，不补插帧。"""
    # 60 fps，最大曝光约 1/158 秒。加减速处逐渐收住，题签与落桌点清楚。
    def region(a, b, ramp):
        return glaze.ease(t, a, a+ramp)*(1-glaze.ease(t, b-ramp, b))

    fast = max(region(.23, 1.22, .16), region(2.50, 4.12, .26),
               region(4.12, 5.47, .18), region(5.25, 6.41, .13))
    if fast <= 0:
        return render(t, studio)
    length = .00315*fast
    weights = (1, 2, 4, 2, 1) if (.42 < t < 1.05 or 4.27 < t < 5.27) else (1, 3, 1)
    mid = len(weights)//2
    accum = 0.
    for i, w in enumerate(weights):
        frame = np.asarray(render(t+length*(i-mid)/mid, studio), dtype='f')
        accum += w*frame*frame
    return Image.fromarray(np.sqrt(accum/sum(weights)).round().astype('uint8'))

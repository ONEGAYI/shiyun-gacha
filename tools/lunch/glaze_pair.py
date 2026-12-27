"""A/B 共用一片金叶、开场、落桌与食器，差别只有走出青花的方式。"""
import importlib
import math

import glaze


def landing(im, t):
    # 承接出画速度 (320,320)：气流把叶子托起一点，落桌后再被碗足颠起。
    u = min(1., max(0., (t-6.)/.65))
    q = 1-(1-u)**2
    lift = 37*math.sin(math.pi*u)**2
    j = max(0., t-6.70)
    rebound = math.sin(17*j)*math.exp(-6*j)
    x = 346+104*q+15*math.sin(math.pi*u)**2 + 23*glaze.ease(t,6.70,7.09)
    y = 733+104*q+65*u*u*(3.-2.*u)-lift-27*max(0.,rebound)
    width = 54-19*q+7*math.sin(math.pi*u)**2
    angle = -16+202*u*u*(3-2*u)+27*rebound
    roll = .78-.53*math.sin(math.pi*u)**2-.23*rebound
    push = glaze.ease(t, 6.9, 8.35)
    glaze.draw_petal(im, x-38*push, y+29*push, width*(1.+.25*push), angle, roll,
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
        if t >= 5.9:
            studio.serve(im,t)
        return im

    return render

"""《折夜成席》V30.3。河水、纸、桌、瓷取实录，只有月印到金箔仍用设计声。"""
import numpy as np

from tools.field_audio import RATE, Session, pcm, publish
from tools.fold import acoustics, nocturne
from tools.fold.score import CLOSE, COUNT, FPS, PRESS, SLAP, CHINA
from tools.lunch.foley import _Mix


def physical():
    s = Session(COUNT/FPS)
    play = s.play
    play('river', (1.90,1.90,3.55), 0, -31, .68, (.24,-.23), (.09,1.29))
    play('bead', (.201,.3416,.61), .39, -23.8, .68, -.31)

    left, right, front, back = (end/FPS for *_,end in CLOSE)
    # 左右页有一重一轻的问答；靠近镜头的纸翼更厚，远端不抢落印。
    play('leaves', (.064,.2688,.423), left, -10, .82, (-.57,-.09), (.056,.05))
    play('spine', (.142,.36,.611), right, -10.8, .82, (.56,.13), (.051,.051))
    play('crease', (.089,.2057,.317), front-.137, -19.5, .75, -.19, (.053,.048))
    play('edge', (.145,.3722,.612), front, -7.9, .73, (-.18,.04), (.07,.045))
    play('curl', (.085,.2475,.337), back, -12.1, 1.09, .16, (.041,.028))
    play('press', (.05,.2249,.455), PRESS/FPS, -6.2, .78, -.06)
    play('board', (.478,.4948,.595), PRESS/FPS+.006, -12, .69, .14)

    # 翼尖先松，再一起摊到桌上。书页贴合和硬封面的低音落在同一帧。
    play('spine', (.758,.863,1.01), 181/FPS, -18, .81, (.16,.39))
    play('curl', (.306,.4108,.61), 188/FPS, -20.5, .81, (.11,-.41), (.046,.076))
    play('open', (.035,.3005,.538), SLAP/FPS, -11.6, .84, (.31,0), (.15,.065))
    play('cover', (.113,.259,.43), SLAP/FPS+.004, -8.3, .83)

    # 碗底先着桌，瓷口稍后才响，随后只留一次极轻的回弹。
    foot = CHINA/FPS
    play('board', (.02,.0735,.233), foot, -6.3, .56)
    play('porcelain', (.785,.8386,.989), foot+.007, -7.3, .51, -.10)
    play('porcelain', (.07,.093,.18), foot+7/FPS, -28, .74, .04)
    s.reflect(1.95,8.50, ((19,.082),(34,.061),(52,.028),(71,.017)))
    return s.bus


def moon():
    # 只开放原设计声的这段，不再调用旧纸轨或合成河水。
    seal = _Mix(COUNT/FPS,30)
    acoustics.inscription(seal)
    # 保留碎裂和回嵌两个音头，缩短箔片的高频尾声，让纸本身的弯折接上。
    time = np.arange(len(seal.bus))/RATE
    gain = np.interp(time, (5.73,5.95,7.16,7.26,7.33,7.40), (1.84,.48,.48,1.84,1.84,0.))
    return seal.bus*gain[:,None]


def stems():
    return nocturne.music(), pcm(physical()+moon())


if __name__ == '__main__':
    publish('V30.3',1080,1920,FPS,COUNT,stems)

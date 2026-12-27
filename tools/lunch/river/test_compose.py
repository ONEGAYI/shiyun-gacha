"""离线分镜接口与共享音画锚点。"""
import unittest
from pathlib import Path
import numpy as np
import compose
from motion import DURATION, FPS


class PrintTests(unittest.TestCase):
    def test_delivery_uses_complete_frames_and_original_room_contract(self):
        from unittest.mock import patch
        for shot,expected in [('A','22.1'),('B','22.2')]:
            with patch.object(Path,'mkdir'), patch.object(compose,'Studio',return_value='title'), \
                    patch.object(compose,'frame',side_effect=lambda root,s,i,studio:i), \
                    patch.object(compose,'encode') as encode, \
                    patch.object(compose,'mux') as mux, \
                    patch.object(compose,'mixdown',return_value='stereo'):
                compose.finish(Path('.'),shot)
                name,out,cut,fetch=encode.call_args.args
                self.assertEqual(name,shot)
                self.assertEqual(cut.version,expected)
                self.assertEqual(round(cut.fps*cut.duration),576)
                self.assertEqual((fetch(0),fetch(575)),(0,575))
                mux.assert_called_once_with(name,out,cut,'stereo')
                self.assertEqual(out,Path('delivery'))

    def test_model_delivers_both_file_and_views(self):
        import tempfile
        from unittest.mock import patch
        import sys
        with tempfile.TemporaryDirectory() as place, \
                patch.object(sys,'argv',['draw',place,'--step','model']), \
                patch.object(compose,'render') as draw, patch('sheet.publish') as page:
            compose.main()
            folder=Path(place).resolve()/'study'
            self.assertEqual(draw.call_args.args[1],'study.py')
            self.assertEqual(draw.call_args.args[2][0],folder)
            page.assert_called_once_with(folder)

    def test_duration(self):
        self.assertEqual(compose.BEGIN,{'A':258,'B':186})
        self.assertEqual((FPS,round(DURATION*FPS)),(60,576))

    def test_music_and_original_foley_survive_together(self):
        # 新的 A 只叠配乐。对齐原始拟音和完整器乐乐句，而不是解码旧有损声轨。
        fx=compose.track('A')
        music=compose.score()
        mix=compose.mixdown('A')
        self.assertEqual(music.shape,(460800,2))
        self.assertTrue(np.isfinite(mix).all())
        self.assertLess(abs(mix).max(),.945)
        for start,end in [(0.,2.),(2.,4.28),(4.6,6.4),(7.8,9.3)]:
            window=slice(round(start*48000),round(end*48000))
            self.assertGreater(np.corrcoef(mix[window].ravel(),music[window].ravel())[0,1],.57)
        for at in [.75,4.69,6.85,7.55]:
            s=slice(round((at-.035)*48000),round((at+.035)*48000))
            self.assertGreater(np.corrcoef(mix[s].ravel(),fx[s].ravel())[0,1],.45)
        self.assertLess(abs(mix[-240:]).max(),.001)
        np.testing.assert_array_equal(compose.track('B'),compose.mixdown('B'))

    def test_music_only_reuses_picture(self):
        from unittest.mock import patch
        import tempfile,sys
        with tempfile.TemporaryDirectory() as d, \
                patch.object(sys,'argv',['draw',d,'--step','music']), \
                patch.object(compose,'render') as render,patch.object(compose,'encode') as encode, \
                patch.object(compose,'mux') as mux,patch.object(compose,'mixdown',return_value='stereo'):
            compose.main()
            encode.assert_not_called()
            render.assert_not_called()
            mux.assert_called_once_with('A',Path(d).resolve()/'delivery',compose.CUTS['A'],'stereo')

    def test_foley_identical_until_the_bridge(self):
        a, b=(compose.track(k) for k in ('A','B'))
        self.assertEqual(a.shape,(460800,2))
        self.assertTrue(np.isfinite(b).all())
        np.testing.assert_allclose(a[:48000*3],b[:48000*3],atol=1e-6)
        self.assertGreater(np.abs(a[215000:249000]-b[215000:249000]).mean(),.005)
        np.testing.assert_allclose(a[336000:],b[336000:],atol=1e-6)
        for x in (a,b):
            # 窗外水声持续到题签收尾，而不是在切回实景时整个环境声轨一起被截断。
            self.assertGreater(x[424800:436800].std(),.001)
            self.assertGreater(abs(x).max(),.60)
            self.assertLess(np.abs(x).max(),.96)
            self.assertGreater(np.abs(x[328400:329720]).max(),.18)

    def test_through_the_arch(self):
        # 同一拱券，不能在接上真实镜头那格突然消失。
        canal=compose.canal
        t=257/60
        self.assertEqual(compose.portal(t,canal(t)).getextrema(),(255,255))
        self.assertEqual(compose.portal(186/60,canal(186/60)).getextrema(),(0,0))
        flat=np.asarray(compose.g.canal(t,print_ink=True),'f')
        self.assertLess(np.abs(flat-np.asarray(canal(t))).max(),1)

    def test_one_exposure_per_frame(self):
        for shot in ('A','B'):
            for i in range(576):
                self.assertEqual(compose.frame_source(shot,i),
                    'ink' if i < compose.BEGIN[shot] else 'A' if i>=411 else shot)
        self.assertRaises(ValueError,compose.frame_source,'A',576)
        self.assertRaises(ValueError,compose.frame_source,'C',30)

    def test_tail_enters_with_steam_then_ink(self):
        plain=compose.Image.new('RGB',(540,1200),(84,95,128))
        class Stamp:
            def _award(self,im,t):
                if t>.76:
                    im.paste((212,4,2),(0,0,540,40))
        a=compose.dress(plain.copy(),'A',437,Stamp())
        b=compose.dress(plain.copy(),'B',437,Stamp())
        np.testing.assert_array_equal(a,b)
        self.assertEqual(a.getpixel((200,37)),(212,4,2))
        self.assertGreater(np.asarray(a)[515:745,:,0].max(),86)
        self.assertEqual(np.asarray(a)[1030:,:,0].max(),84)

    def test_painted_border_has_no_underexposed_overlap(self):
        # 横向接片比两边的天然水纹还要暗，就会在釉面上出现一只矩形画框。
        im = np.asarray(compose.wide_canal(),dtype='f').mean(2)
        for pos in (372,1572):
            row=im[pos-2:pos+2,630:1530].mean(1)
            self.assertLess(max(abs(np.diff(row))), 12)
        for pos in (810,1350):
            col=im[500:1470,pos-2:pos+2].mean(0)
            self.assertLess(max(abs(np.diff(col))), 15)

    def test_mural_freezes_with_the_camera(self):
        # 匙底画不能在最后一格突然换成五组移位水波的叠印。
        centre=np.array(compose.center_patch(compose.wide_canal()),'f')
        still=np.array(compose.canal(4.30),'f')
        self.assertLess(np.mean(np.abs(centre[50:-50,50:-50]-still[50:-50,50:-50])),1.)
        self.assertEqual(compose.settle(257/60,None).size,(540,1200))
        self.assertAlmostEqual(compose.mural_time(4.30),4.30)
        self.assertAlmostEqual(compose.mural_time(3.82),3.82)
        self.assertLess(4.30-compose.mural_time(257/60),.002)

    def test_leaf_tip_carries_forward_into_the_first_3d_exposure(self):
        # 首张微距和出桥的实测质心、外形及釉下散射色。前一格不能先向右多走六像素。
        for shot,x,y,blue in [('A',356,731,96),('B',362,740,84)]:
            still=compose.Image.new('RGB',(540,1200),(65,119,123))
            compose.print_leaf(still,257/60,shot)
            pixels=np.asarray(still,dtype='f')
            mask=(pixels[:,:,0]>190)&((pixels[:,:,0]-pixels[:,:,2])>72)
            yy,xx=np.where(mask)
            self.assertLess(abs(xx.mean()-x),1.25)
            self.assertLess(abs(yy.mean()-y),2.3)
            self.assertTrue(79<=np.ptp(xx)<=89)
            self.assertLess(abs(pixels[mask,2].mean()-blue),16.)

    def test_teahouse_is_blue_before_the_timber_gets_its_colour(self):
        # 同一处红棕梁柱刚从拱内露出时先服从釉下色，之后才呈现木头本色。
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)
            for folder in ('ink','final'):
                (work/folder).mkdir()
            chroma=[]
            for frame in (202,228):
                base=compose.canal(frame/60)
                base.save(work/'ink'/f'{frame:04d}.png')
                wood=compose.Image.new('RGB',base.size,(201,98,47))
                wood.save(work/'final'/f'B-{frame:04d}.png')
                out=np.asarray(compose.frame(work,'B',frame,None),'f')
                hit=(np.asarray(compose.portal(frame/60,base))>254)&(compose.g.Y<590)
                self.assertGreater(hit.sum(),1000)
                rgb=out[hit].mean(0)
                chroma.append(rgb[0]-rgb[2])
            self.assertLess(chroma[0],0)
            self.assertGreater(chroma[1],110)

    def test_ink_to_glaze_rolls_off_highlights_without_flattening_the_blue(self):
        sample=compose.settle(257/60,None)
        toned=compose.ceramic(sample,257/60)
        self.assertTrue(np.array_equal(compose.ceramic(sample,3.88),sample))
        rgb=np.asarray(toned)
        self.assertLess(rgb[:100].mean(),208.)
        self.assertGreater(rgb[...,2].astype('f').mean()-rgb[...,0].mean(),47.)
        self.assertGreater(rgb.std(),36.)

    def test_preserves_the_porcelain_sky_in_the_ink(self):
        image = compose.wide_canal()
        self.assertGreater(image.width, image.height)
        self.assertGreaterEqual(image.height, 1800)
        core=compose.center_patch(image)
        self.assertEqual(core.size,(540,1200))
        self.assertGreater(np.asarray(core).std(),32)
        self.assertGreater(np.asarray(core)[:,:,2].mean(),np.asarray(core)[:,:,0].mean()+23)

import unittest

from measure import PACKAGE, ACT, layer_names, request, complete, presentation


class CollectionTest(unittest.TestCase):
    def test_only_identified_application_surface(self):
        window = f'VRI-{PACKAGE}/{ACT}#6522'
        sv = f'SurfaceView[{PACKAGE}/{ACT}](BLAST)#6531'
        records = '\n'.join('RequestedLayerState{'+name+' parentId=5778}' for name in
                            [window, sv, 'Background for '+sv, 'SurfaceView[other/other]#80', sv+';cmd'])
        self.assertEqual([window], layer_names(records, 'base'))
        self.assertEqual([sv], layer_names(records, 'direct'))
        self.assertEqual([], layer_names(window, 'direct'))
        self.assertEqual([], layer_names('VRI-'+PACKAGE+'.other/'+ACT+'#632', 'pace'))

    def test_vivo_blast_keeps_the_prefix_needed_for_the_query(self):
        sv=f'7bc716e SurfaceView[{PACKAGE}/{ACT}]'
        live=sv+'(BLAST) 12-26 18:19:39.200#105457'
        container=sv+' 12-26 18:19:39.199#105456'
        raw='\n'.join('RequestedLayerState{'+x+' parentId=105456}' for x in
                      [container, 'Background for '+container, live])
        self.assertEqual([live,container], layer_names(raw, 'direct'))
        self.assertEqual([live,container], layer_names(raw, 'locked'))

    def test_request_scope(self):
        self.assertEqual('2 base witness', request(2, 'base', True))
        self.assertEqual('3 direct plain', request(3, 'direct', False))
        self.assertEqual('3 locked plain', request(3, 'locked', False))
        with self.assertRaises(ValueError):
            request(3, 'locked', True)
        for n,m,w in [(0,'base',False),(6,'base',False),(1,'direct',True),(1,'any',False)]:
            with self.assertRaises(ValueError):
                request(n,m,w)

    def test_never_infer_presents_from_the_ready_column(self):
        rows = '8333000\n100 120 115\n222 9223372036854775807 226\n230 250 248\n230 250 248\n'
        self.assertEqual([120,250], presentation(rows))
        self.assertEqual([], presentation('0 0 0\n'))

    def test_require_whole_runs(self):
        body = 'run,1,8000,11400008000,0,683,0\ndraw,198,1,100,150,1\ndevice,12,20,120.0,0,440000,0'
        self.assertTrue(complete(body,1))
        self.assertFalse(complete(body,2))
        self.assertFalse(complete(body.replace(',683,0', ',683,1'),1))
        self.assertFalse(complete(body.replace('11400008000','1111111'),1))


if __name__=='__main__':
    unittest.main()

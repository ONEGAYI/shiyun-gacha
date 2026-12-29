"""用 Gradle 离线检查美术任务的增量输入，不加载 Android 插件或执行渲染。"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
WRAPPER = ROOT / ('gradlew.bat' if os.name == 'nt' else 'gradlew')
CHECK = """
// 只替代宿主的源集挂载点；输入取自生产任务，由 Gradle 解析。
def mount = [srcDir: { ignored -> }]
def folders = [assets: mount, res: mount]
ext.android = [sourceSets: [main: folders, probe: folders, animatic: folders]]
tasks.register('preBuild')
['art', 'animatic', 'dinner', 'lunch'].each { script ->
    apply from: new File(project.property('sourceDir'), script + '.gradle')
}
gradle.taskGraph.whenReady {
    def device = file('tools/art/render_device.py')
    def font = file(System.getenv('SHIYUN_CALLIGRAPHY'))
    ['bakeScene', 'prepareDinnerFrames', 'prepareLunchRoom', 'prepareDinnerPaper'].each { name ->
        def inputs = tasks.named(name).get().inputs
        assert inputs.properties.renderDevice == 'CPU' : name
        assert device in inputs.files.files : name
    }
    ['prepareDinnerBowl', 'prepareThreeTakes'].each { name ->
        assert font in tasks.named(name).get().inputs.files.files : name
    }
    assert file('tools/lunch/river/room_grid.py') in tasks.named('prepareLunchRoom').get().inputs.files.files
    ['compact.py', 'mobile_trays.py', 'tray_quality.py', 'catalog_stills.py'].each { component ->
        assert file('tools/breakfast/' + component) in tasks.named('prepareDinnerBowl').get().inputs.files.files : component
    }
    def paper = tasks.named('prepareDinnerPaper').get()
    def rail = tasks.named('prepareDinnerRail').get()
    def stock = tasks.named('prepareDinnerStock').get()
    def live = tasks.named('prepareDinner').get()
    [paper, rail, stock].each { task ->
        assert gradle.taskGraph.hasTask(task) : task.name
        assert file('tools/fold/score.py') in task.inputs.files.files : task.name
    }
    assert !gradle.taskGraph.hasTask(':prepareDinnerFrames')
    assert live instanceof Sync
    assert live.destinationDir == file('build/generated/dinner-live/assets')
    assert rail.outputs.files.files*.name.toSet() == ['rail.bin', 'hinges.bin'].toSet()
    ['tools/fold/pressroom.py', 'tools/fold/filigree.py', 'art/fold/01.png', 'art/fold/02.png',
     'art/fold/03.png'].each { name -> assert file(name) in paper.inputs.files.files : name }
    assert file('tools/fold/stock.py') in stock.inputs.files.files
    assert file('tools/fold/hinges.py') in rail.inputs.files.files
    println 'BAKE_INPUTS_OK'
}
"""


class BakeInputsTest(unittest.TestCase):
    def test_legacy_mix_reports_how_to_restore_the_originals(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'settings.gradle').touch()
            (Path(tmp) / 'build.gradle').write_text(CHECK.split('gradle.taskGraph.whenReady')[0], encoding='utf-8')
            result = subprocess.run(
                [WRAPPER, '--offline', '--console=plain', '--continue',
                 f'-PsourceDir={ROOT / "app"}', 'bakeSound', 'mixAnimatic'],
                cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                encoding='utf-8', errors='replace')
            self.assertNotEqual(result.returncode, 0)
            self.assertGreaterEqual(result.stdout.count('tools/archive/originals.py restore'), 2, result.stdout)

    def test_device_and_custom_font_are_gradle_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'settings.gradle').touch()
            (Path(tmp) / 'build.gradle').write_text(CHECK, encoding='utf-8')
            # dry-run 只检查文件身份，不读取字形。
            font = Path(tmp) / 'font with spaces.ttc'
            font.touch()
            result = subprocess.run(
                [WRAPPER, '--offline', '--dry-run', '--console=plain', '--no-daemon',
                 f'-PsourceDir={ROOT / "app"}', 'prepareDinner'],
                cwd=tmp, env=dict(os.environ, SHIYUN_RENDER_DEVICE='CPU', SHIYUN_CALLIGRAPHY=str(font)),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn('BAKE_INPUTS_OK', result.stdout)


if __name__ == '__main__':
    unittest.main()

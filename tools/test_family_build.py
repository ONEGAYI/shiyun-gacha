"""离线检查 Android 变体和任务图。只做 Gradle dry-run，不烘焙素材或生成 APK。"""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")
PACKAGE = "com.suian.shiyungacha.probe"
THREE = {"prepareThreeTakes", "compileThreeMaterials"}
FEAST = {"prepareFeastTable", "prepareFeastPlates", "prepareFeastInk"}
LUNCH = {"prepareLunch" + key for key in ("Canal", "Room", "Sound", "Camera")}

# 读取 AGP 实际配置；仅看 APK 的任务名无法发现挂错 Manifest、资源目录或测试源集。
INSPECT = """
def variants = [:]
gradle.beforeProject { p ->
    p.pluginManager.withPlugin('com.android.application') {
        p.androidComponents.onVariants(p.androidComponents.selector().all()) { v ->
            variants[v.name] = v
        }
    }
}
gradle.taskGraph.whenReady { graph ->
    def app = gradle.rootProject.project(':app')
    def name = graph.hasTask(':app:assembleProbe') ? 'probe' : 'animatic'
    def variant = variants[name]
    def build = app.android.buildTypes[name]
    def sources = app.android.sourceSets[name]
    def tests = app.android.sourceSets['test' + name.capitalize()]
    def path = { file -> app.relativePath(file).replace(File.separator, '/') }
    // assemble 的任务排序不能证明 lint 单独运行时能拿到食器；沿依赖边检查。
    def usesSparrow = [] as Set
    def usesBirdSound = [] as Set
    def usesDinner = [] as Set
    def usesFoldAudio = [] as Set
    def usesPlates = [] as Set
    def usesPack = [] as Set
    graph.allTasks.each { task ->
        if (task.path == ':app:prepareSparrow' ||
                graph.getDependencies(task).any { it in usesSparrow }) usesSparrow.add(task)
        if (task.path == ':app:prepareSparrowSound' ||
                graph.getDependencies(task).any { it in usesBirdSound }) usesBirdSound.add(task)
        if (task.path == ':app:prepareDinner' ||
                graph.getDependencies(task).any { it in usesDinner }) usesDinner.add(task)
        if (task.path == ':app:prepareFoldAudio' ||
                graph.getDependencies(task).any { it in usesFoldAudio }) usesFoldAudio.add(task)
        if (task.path == ':app:prepareFeastPlates' ||
                graph.getDependencies(task).any { it in usesPlates }) usesPlates.add(task)
        if (task.path == ':app:prepareBasePack' ||
                graph.getDependencies(task).any { it in usesPack }) usesPack.add(task)
    }
    def info = [
        id: variant.applicationId.get(), code: variant.outputs.first().versionCode.get(),
        signing: build.signingConfig?.name, debuggable: build.debuggable,
        version: variant.outputs.first().versionName.get(),
        familyTitle: build.manifestPlaceholders["familyTitle"],
        manifest: path(sources.manifest.srcFile),
        java: sources.java.srcDirs.collect(path), tests: tests.java.srcDirs.collect(path),
        assets: sources.assets.srcDirs.collect(path), res: sources.res.srcDirs.collect(path),
        tasks: graph.allTasks.findAll { it.project == app }*.name,
        staging: graph.allTasks.findAll { it.path == ':app:buildBasePack' }.collectMany {
            it.outputs.files.files.collect(path)
        },
        syncPack: graph.allTasks.any { it.path == ':app:prepareBasePack' && it instanceof org.gradle.api.tasks.Sync },
        plateConsumers: usesPlates*.name, packConsumers: usesPack*.name, sparrowConsumers: usesSparrow*.name,
        birdSoundConsumers: usesBirdSound*.name, dinnerConsumers: usesDinner*.name, foldAudioConsumers: usesFoldAudio*.name,
    ]
    println 'FAMILY=' + groovy.json.JsonOutput.toJson(info)
}
"""


def inspect(variant, *flags):
    with TemporaryDirectory() as temp:
        init = Path(temp) / "inspect.gradle"
        init.write_text(INSPECT, encoding="utf-8")
        result = subprocess.run([
            WRAPPER, "--offline", "--dry-run", "--console=plain", "-I", init, *flags,
            f":app:test{variant}UnitTest", f":app:assemble{variant}",
        ], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace")
        for line in result.stdout.splitlines():
            if not result.returncode and line.startswith("FAMILY="):
                return json.loads(line.removeprefix("FAMILY="))
        raise AssertionError(f"Gradle exit={result.returncode}\n{result.stdout}")


class FamilyBuild(unittest.TestCase):
    def assert_feast(self, model, variant):
        self.assertIn("src/feast/java", model["java"])
        self.assertIn("src/feastTest/java", model["tests"])
        self.assertIn("build/generated/animatic/res", model["res"])
        self.assertIn("build/three-materials", model["assets"])
        for folder in ("animatic", "three", "feast-table"):
            self.assertIn(f"build/generated/{folder}/assets", model["assets"])
        for folder in ("feast-trays", "feast-signs"):
            self.assertEqual(variant == "Animatic", f"build/generated/{folder}/assets" in model["assets"])
        tasks = model["tasks"]
        required = THREE | FEAST | {"generateStage", "compileStage", "shootAnimatic", "mixAnimatic"}
        self.assertFalse(required.difference(tasks))
        self.assertLess(tasks.index(f"compile{variant}Kotlin"), tasks.index("prepareFeastPlates"))
        self.assertLess(tasks.index("prepareFeastPlates"), tasks.index(f"merge{variant}Assets"))

    def test_default_probe(self):
        model = inspect("Probe")
        self.assertEqual(PACKAGE, model["id"])
        self.assertEqual("食运降临", model["familyTitle"])
        self.assertEqual("debug", model["signing"])
        self.assertFalse(model["debuggable"])
        self.assertGreaterEqual(model["code"], 10)
        self.assertEqual("src/probe/AndroidManifest.xml", model["manifest"])
        self.assertIn("src/animatic/java", model["java"])
        self.assertNotIn("compileAnimaticKotlin", model["tasks"])
        self.assert_feast(model, "Probe")
        self.assertIn("build/generated/base-pack/assets", model["assets"])
        self.assertTrue(model["syncPack"])
        self.assertIn("build/packs/base.sypack", model["staging"])
        self.assertFalse(any(path.startswith(root + "/") for path in model["staging"] for root in model["assets"]))
        self.assertNotIn("testProbeUnitTest", model["packConsumers"])
        for name in ("mergeProbeAssets", "generateProbeLintVitalReportModel", "lintVitalAnalyzeProbe"):
            self.assertIn(name, model["packConsumers"])
        for before in ("prepareFeastPlates", "prepareDinnerBowl", "prepareFeastInk"):
            self.assertLess(model["tasks"].index(before), model["tasks"].index("buildBasePack"))
        self.assertLess(model["tasks"].index("buildBasePack"), model["tasks"].index("prepareBasePack"))
        self.assertIn("build/generated/sparrow/assets", model["assets"])
        self.assertIn("prepareSparrow", model["tasks"])
        self.assertIn("prepareDinnerBowl", model["tasks"])
        self.assertNotIn("build/generated/dinner-bowl/assets", model["assets"])
        self.assertNotIn("build/generated/feast-catalog/assets", model["assets"])
        self.assertIn("build/generated/feast-controls/assets", model["assets"])
        for stem, consumers in (("sparrow", "birdSoundConsumers"), ("dinner", "dinnerConsumers"),
                                ("fold-audio", "foldAudioConsumers")):
            self.assertIn(f"build/generated/{stem}/assets", model["assets"])
            self.assertNotIn("testProbeUnitTest", model[consumers])
            for name in ("mergeProbeAssets", "generateProbeLintVitalReportModel", "lintVitalAnalyzeProbe"):
                self.assertIn(name, model[consumers])
        self.assertNotIn("testProbeUnitTest", model["sparrowConsumers"])
        for name in ("mergeProbeAssets", "generateProbeLintVitalReportModel", "lintVitalAnalyzeProbe"):
            self.assertIn(name, model["sparrowConsumers"])
        for part in ("canal", "room", "sound", "camera"):
            self.assertIn(f"build/generated/lunch-{part}/assets", model["assets"])
        self.assertTrue((LUNCH | {"prepareFeastControls", "prepareBasePack"}).issubset(model["tasks"]))
        self.assertNotIn("prepareFeastCatalog", model["tasks"])
        for name in LUNCH:
            self.assertLess(model["tasks"].index(name), model["tasks"].index("mergeProbeAssets"))
        self.assertNotIn("testProbeUnitTest", model["plateConsumers"])
        self.assertIn("generateProbeLintVitalReportModel", model["plateConsumers"])
        self.assertIn("lintVitalAnalyzeProbe", model["plateConsumers"])

    def test_distribution_preserves_family_but_is_unsigned_and_separate(self):
        model = inspect("Probe", "-PshiyunDistribution=true")
        self.assertEqual("com.suian.shiyungacha", model["id"])
        self.assertIsNone(model["signing"])
        self.assertEqual("食运降临·正式", model["familyTitle"])
        self.assertFalse(model["debuggable"])
        self.assertEqual("src/probe/AndroidManifest.xml", model["manifest"])
        versions = dict(line.split("=", 1) for line in
                        (ROOT / "app/version.properties").read_text().splitlines() if "=" in line)
        self.assertEqual(versions["versionName"], model["version"])
        self.assertEqual(int(versions["versionCode"]), model["code"])
        self.assertIn("build/generated/base-pack/assets", model["assets"])
        self.assertTrue({"prepareLunchRoom", "prepareSparrow", "prepareDinner", "prepareBasePack"}
                        .issubset(model["tasks"]))
        self.assert_feast(model, "Probe")

    def test_standalone_feast(self):
        model = inspect("Animatic", "-Ptriptych", "-Pfeast")
        self.assertEqual(PACKAGE + ".animatic.feast", model["id"])
        self.assertEqual("src/feast/AndroidManifest.xml", model["manifest"])
        self.assertNotIn("compileProbeKotlin", model["tasks"])
        self.assert_feast(model, "Animatic")
        self.assertNotIn("build/generated/base-pack/assets", model["assets"])
        self.assertFalse(model["packConsumers"])
        self.assertNotIn("prepareSparrow", model["tasks"])
        self.assertNotIn("prepareDinnerBowl", model["tasks"])
        self.assertFalse(model["dinnerConsumers"] or model["birdSoundConsumers"])
        self.assertFalse(model["foldAudioConsumers"])
        self.assertNotIn("prepareFeastCatalog", model["tasks"])
        self.assertFalse(any("lunch-" in folder for folder in model["assets"]))
        self.assertTrue((LUNCH - {"prepareLunchCamera"}).isdisjoint(model["tasks"]))

    def test_screenings_do_not_package_feast(self):
        for flags, suffix in [((), ".animatic"), (("-Ptriptych",), ".animatic.trio")]:
            with self.subTest(suffix=suffix):
                model = inspect("Animatic", *flags)
                self.assertEqual(PACKAGE + suffix, model["id"])
                self.assertEqual("src/animatic/AndroidManifest.xml", model["manifest"])
                self.assertNotIn("src/feast/java", model["java"])
                self.assertNotIn("src/feastTest/java", model["tests"])
                self.assertFalse(any("feast-" in path for path in model["assets"]))
                self.assertFalse(model["packConsumers"])
                self.assertFalse(model["dinnerConsumers"] or model["birdSoundConsumers"])
                self.assertFalse(model["foldAudioConsumers"])
                self.assertTrue((FEAST | LUNCH).isdisjoint(model["tasks"]))
                self.assertEqual(THREE if flags else set(), THREE.intersection(model["tasks"]))


if __name__ == "__main__":
    unittest.main()

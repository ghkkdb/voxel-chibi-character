import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const repo = fileURLToPath(new URL('../', import.meta.url));
const [id = 'moss-courier', mode] = process.argv.slice(2);
const examples = {
  'moss-courier': {title: '苔汐 · Moss', port: '4218'},
  'rose-coat': {title: '粉绒外套', port: '4248', description: '圆领粉绒外套 · 发梢与胸前吊饰动态'},
  'blue-ribbon': {title: '浅蓝花结', port: '4251', description: '碎花吊带 · 侧马尾与胸前吊坠动态'},
};
if (!Object.hasOwn(examples, id) || (mode && mode !== '--static')) {
  throw new Error('Usage: build-moss.mjs [moss-courier | rose-coat | blue-ribbon] [--static]');
}
const {title, port, description} = examples[id];
const staticOnly = mode === '--static';
const example = path.join(repo, 'examples', id);
const mossSource = path.join(repo, 'examples', 'moss-courier', 'source');
const scratch = path.join(repo, '.smoke');
mkdirSync(scratch, { recursive: true });
const staging = mkdtempSync(path.join(scratch, 'moss-build-'));
const project = path.join(staging, 'project');
const character = path.join(project, 'character');
const artifacts = path.join(staging, 'output');
const output = path.join(example, 'output');

function run(executable, args, cwd) {
  const result = spawnSync(executable, args, { cwd, stdio: 'inherit' });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${path.basename(executable)} failed (${result.status ?? result.signal})`);
}

try {
  run(process.execPath, [
    path.join(repo, 'skills', 'voxel-chibi-character', 'scripts', 'scaffold.mjs'),
    project, id, title, port, '--menu-actions',
  ], repo);
  for (const file of readdirSync(mossSource)) {
    const baseline = readFileSync(path.join(mossSource, file), 'utf8');
    const content = id === 'moss-courier' ? baseline : baseline
      .replaceAll('moss-courier', id)
      .replaceAll('苔汐 · Moss', title)
      .replaceAll('海雾观测站信使 · 短发与围巾动态', description);
    writeFileSync(path.join(character, file), content);
  }
  if (id !== 'moss-courier') {
    const source = path.join(example, 'source');
    for (const file of readdirSync(source)) {
      copyFileSync(path.join(source, file), path.join(character, file));
    }
  }
  copyFileSync(path.join(example, 'character-spec.json'), path.join(project, 'character-spec.json'));

  mkdirSync(output, { recursive: true });
  run(process.execPath, [path.join(character, 'export.mjs')], project);
  if (staticOnly) {
    copyFileSync(path.join(character, id + '.glb'), path.join(output, id + '.glb'));
  } else {
    for (const file of ['rig-export.mjs', 'export-props.mjs', 'test-expressions.mjs', 'test-moss-motion.mjs']) {
      run(process.execPath, [path.join(character, file)], project);
    }
    run(process.env.VOXEL_PYTHON || 'python', [
      path.join(project, 'scripts', 'build_html.py'), '--project', project,
      '--output', path.join(artifacts, id + '.html'), '--title', title,
    ], project);
    for (const file of [id + '.glb', id + '-rigged.glb', 'moss-menu.glb', 'moss-stool.glb', 'moss-dining-menu.glb', 'moss-dining-table.glb']) {
      copyFileSync(path.join(character, file), path.join(output, file));
    }
    for (const file of [id + '.html', id + '-dynamics.html']) {
      copyFileSync(path.join(artifacts, file), path.join(output, file));
    }
  }
  console.log(`${title}: ${output}`);
} finally {
  const resolvedStaging = path.resolve(staging);
  if (path.dirname(resolvedStaging) === path.resolve(scratch)
      && path.basename(resolvedStaging).startsWith('moss-build-')) {
    rmSync(resolvedStaging, { recursive: true, force: true });
  }
}

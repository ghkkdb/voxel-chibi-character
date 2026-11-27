import { BoxGeometry, Group, Matrix4, Mesh, MeshStandardMaterial, Vector3 } from 'three';

function panel(parent, material, size, position) {
  const mesh = new Mesh(new BoxGeometry(...size), material);
  mesh.position.set(...position);
  parent.add(mesh);
}

export function createMenuProp() {
  const menu = new Group();
  menu.name = 'MenuProp';
  const cover = new MeshStandardMaterial({color: '#38756b', roughness: 1});
  const paper = new MeshStandardMaterial({color: '#f3e5bd', roughness: 1});
  const ink = new MeshStandardMaterial({color: '#5f7369', roughness: 1});
  const accent = new MeshStandardMaterial({color: '#c47c40', roughness: 1});

  panel(menu, cover, [.60, .40, .029], [0, 0, 0]);
  panel(menu, paper, [.55, .35, .013], [0, 0, .018]);
  panel(menu, cover, [.019, .40, .043], [0, 0, .007]);
  for (const column of [-1, 1]) {
    panel(menu, accent, [.13, .024, .006], [column * .136, .112, .026]);
    for (const [row, width] of [[.044, .155], [-.020, .118], [-.084, .143]]) {
      panel(menu, ink, [width, .012, .005], [column * .136, row, .026]);
    }
  }
  return menu;
}

export function createDiningMenuProp() {
  const menu = new Group();
  menu.name = 'DiningMenuProp';
  menu.scale.set(1.24, 1.23, 1);
  const cover = new MeshStandardMaterial({color: '#a14939', roughness: 1});
  const spine = new MeshStandardMaterial({color: '#6e352a', roughness: 1});
  const paper = new MeshStandardMaterial({color: '#f4e4ba', roughness: 1});
  const ink = new MeshStandardMaterial({color: '#6c5a4b', roughness: 1});
  const gold = new MeshStandardMaterial({color: '#e6b56b', roughness: 1});
  panel(menu, spine, [.028, .54, .033], [0, 0, 0]);
  for (const side of [-1, 1]) {
    const leaf = new Group();
    leaf.rotation.y = side * .19;
    menu.add(leaf);
    panel(leaf, cover, [.46, .54, .028], [side * .23, 0, 0]);
    panel(leaf, paper, [.425, .499, .012], [side * .23, 0, -.016]);
    panel(leaf, gold, [.17, .021, .004], [side * .23, .169, -.023]);
    for (const offset of [.101, .037, -.027, -.091, -.155]) {
      panel(leaf, ink, [.217, .012, .004], [side * .204, offset, -.023]);
      panel(leaf, ink, [.045, .012, .004], [side * .379, offset, -.023]);
    }
    panel(leaf, gold, [.298, .012, .006], [side * .236, .185, .016]);
    panel(leaf, gold, [.298, .012, .006], [side * .236, -.185, .016]);
    panel(leaf, gold, [.055, .055, .006], [side * .236, 0, .016]);
  }
  return menu;
}

export function createDiningTableProp() {
  const table = new Group();
  table.name = 'DiningTableProp';
  const top = new MeshStandardMaterial({color: '#b98559', roughness: 1});
  const base = new MeshStandardMaterial({color: '#6b4936', roughness: 1});
  panel(table, top, [2.72, .105, 1.72], [0, 1.1405, 0]);
  for (const x of [-1.192, 1.192]) for (const z of [-.71, .71]) {
    panel(table, base, [.145, 1.093, .145], [x, .5465, z]);
  }
  // The two seats face each other across the open ends. Only the long sides need aprons.
  for (const x of [-1.192, 1.192]) {
    panel(table, base, [.09, .112, 1.42], [x, 1.038, 0]);
  }
  return table;
}

export function createStoolProp() {
  const stool = new Group();
  stool.name = 'StoolProp';
  const wood = new MeshStandardMaterial({color: '#926342', roughness: 1});
  const darkWood = new MeshStandardMaterial({color: '#624734', roughness: 1});
  panel(stool, wood, [.90, .096, .61], [0, .511, 0]);
  for (const x of [-.355, .355]) for (const z of [-.226, .226]) {
    panel(stool, darkWood, [.084, .465, .084], [x, .2325, z]);
  }
  for (const x of [-.355, .355]) {
    panel(stool, wood, [.055, .048, .39], [x, .20, 0]);
  }
  return stool;
}

export function createActionProps(scene, rig, proportions = {}) {
  const menu = createMenuProp();
  const diningMenu = createDiningMenuProp();
  const diningMenuSize = diningMenu.scale.clone();
  const table = createDiningTableProp();
  const stool = createStoolProp();
  const oppositeStool = stool.clone(true);
  oppositeStool.name = 'OppositeStoolProp';
  oppositeStool.rotation.y = Math.PI;
  scene.add(menu, diningMenu, stool, oppositeStool, table);
  menu.rotation.x = -Math.PI * .48;
  table.position.z = 1.14;
  // Scale the seat to the leg arc used by the exported animation.
  const {hipY = 1.1567554401435407, kneeY = .6724725675598087} = proportions;
  const lowerLegReference = .6724725675598087;
  const thighReference = 1.1567554401435407 - lowerLegReference;
  stool.scale.y = kneeY / lowerLegReference;
  stool.position.z = -.52 + thighReference - (hipY - kneeY);
  table.scale.y = stool.scale.y;
  oppositeStool.position.z = 2 * table.position.z - stool.position.z;
  oppositeStool.scale.copy(stool.scale);

  const left = rig.getObjectByName('handL') ?? rig.getObjectByName('hand.L');
  const right = rig.getObjectByName('handR') ?? rig.getObjectByName('hand.R');
  const leftPosition = new Vector3();
  const rightPosition = new Vector3();
  const across = new Vector3();
  const up = new Vector3();
  const normal = new Vector3();
  // Tilt the top away from the reader about the grip line, keeping the lower
  // corners at the hands while giving the chin and fringe room above the book.
  const openBookUp = new Vector3(0, .46, .888).normalize();
  const basis = new Matrix4();
  function update(name, time = 0, duration = 0, sitDuration = 0, risingFromTable = false) {
    const dining = name === 'Dine_Read_Menu';
    const seatedReading = name === 'Sit_Read_Menu' || dining;
    const timeWithMenu = time - (seatedReading ? sitDuration : 0);
    const open = Math.max(0, Math.min(1, (timeWithMenu - .25) / .35, (duration - time - .16) / .4));
    menu.visible = (name === 'Read_Menu' || name === 'Sit_Read_Menu') && open > 0;
    const diningOpen = Math.max(0, Math.min(1, (timeWithMenu - .65) / .35, (duration - time - .65) / .35));
    diningMenu.visible = dining && diningOpen > 0;
    table.visible = dining || risingFromTable;
    oppositeStool.visible = table.visible;
    stool.visible = name === 'Sit_Down' || seatedReading;
    if (diningMenu.visible) {
      left.localToWorld(leftPosition.set(.085, 0, 0));
      right.localToWorld(rightPosition.set(-.085, 0, 0));
      across.subVectors(leftPosition, rightPosition).normalize();
      normal.crossVectors(across, openBookUp).normalize();
      up.crossVectors(normal, across);
      diningMenu.quaternion.setFromRotationMatrix(basis.makeBasis(across, up, normal));
      diningMenu.position.copy(leftPosition).lerp(rightPosition, .5).addScaledVector(up, .196 * diningMenuSize.y * diningOpen);
      diningMenu.position.addScaledVector(normal, .062 * diningOpen);
      diningMenu.scale.copy(diningMenuSize).multiplyScalar(diningOpen);
    } else if (menu.visible) {
      left.getWorldPosition(leftPosition);
      right.getWorldPosition(rightPosition);
      menu.position.copy(leftPosition).lerp(rightPosition, .5);
      menu.position.y += .075;
      menu.position.z += .11;
      menu.scale.setScalar(open);
    }
  }
  update();
  return {menu, diningMenu, stool, oppositeStool, table, update};
}

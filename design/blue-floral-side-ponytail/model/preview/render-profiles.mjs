export const RENDER_PROFILES = {
  'voxel-flat': {
    label: 'Voxel Flat Vertex Color',
    background: '#16283a',
    floorColor: '#20364d',
    toneMapping: 'None',
    toneMappingExposure: 1.0,
    flatShading: true,
    lighting: {
      hemiSky: '#ffffff',
      hemiGround: '#6d88a8',
      hemiIntensity: 1.35,
      keyColor: '#fff7eb',
      keyIntensity: 1.8,
      keyPosition: [-6, 10, 8],
      fillColor: '#cfe4ff',
      fillIntensity: 0.75,
      fillPosition: [7, 5, -7]
    }
  },
  'clay-matte': {
    label: 'Warm Matte Clay Studio',
    background: '#f2ebe1',
    floorColor: '#e7ded1',
    toneMapping: 'ACESFilmic',
    toneMappingExposure: 1.05,
    flatShading: false,
    lighting: {
      hemiSky: '#fffaf2',
      hemiGround: '#c7b6a1',
      hemiIntensity: 1.45,
      keyColor: '#fff3e2',
      keyIntensity: 1.85,
      keyPosition: [-3.2, 5.5, 4.2],
      fillColor: '#e8effa',
      fillIntensity: 0.75,
      fillPosition: [3.5, 3.0, -3.5],
      rimColor: '#fff8ee',
      rimIntensity: 0.55,
      rimPosition: [0.0, 4.0, -4.5]
    }
  },
  'lowpoly-pbr': {
    label: 'Crisp Low-Poly Studio',
    background: '#e9ece6',
    floorColor: '#dde2d8',
    toneMapping: 'ACESFilmic',
    toneMappingExposure: 1.1,
    flatShading: false,
    lighting: {
      hemiSky: '#ffffff',
      hemiGround: '#889b80',
      hemiIntensity: 1.4,
      keyColor: '#fff6e5',
      keyIntensity: 2.0,
      keyPosition: [-5, 9, 7],
      fillColor: '#d7e9ff',
      fillIntensity: 0.85,
      fillPosition: [6, 5, -6]
    }
  },
  'toon-cel': {
    label: 'Bright Stylized Cel',
    background: '#eef2f7',
    floorColor: '#dfe6ef',
    toneMapping: 'NoToneMapping',
    toneMappingExposure: 1.0,
    flatShading: false,
    lighting: {
      hemiSky: '#ffffff',
      hemiGround: '#b4c3d8',
      hemiIntensity: 2.1,
      keyColor: '#fffaf0',
      keyIntensity: 1.35,
      keyPosition: [-4, 7, 6],
      fillColor: '#dcebff',
      fillIntensity: 0.7,
      fillPosition: [5, 4, -5]
    }
  }
};

export function getRenderProfile(id) {
  return RENDER_PROFILES[id] ?? RENDER_PROFILES['clay-matte'];
}

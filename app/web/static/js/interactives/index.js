// Registry of lesson interactives. Each one has the same small interface:
//   enterStage(stageId, slot), afterPredict(), tutor() -> { current_n }
import { createFactorTree } from "./factor-tree.js";
import { createMakeSquare } from "./make-square.js";
import { createPairingBoard } from "./pairing-board.js";
import { createRootTiles } from "./root-tiles.js";
import { createSquareGrid } from "./square-grid.js";
import { createCubeLab } from "./cube-lab.js";
import { createExponentLab } from "./exponent-lab.js";
import { createPowersLab } from "./powers-lab.js";
import { createPatternLab } from "./pattern-lab.js";
import { createLongDivision } from "./long-division.js";
import { createRootEstimator } from "./root-estimator.js";
import { createStoryDecoder } from "./story-decoder.js";

const REGISTRY = {
  square_grid: createSquareGrid,
  root_tiles: createRootTiles,
  factor_tree: createFactorTree,
  pairing_board: createPairingBoard,
  make_square: createMakeSquare,
  root_estimator: createRootEstimator,
  long_division: createLongDivision,
  story_decoder: createStoryDecoder,
  pattern_lab: createPatternLab,
  cube_lab: createCubeLab,
  exponent_lab: createExponentLab,
  powers_lab: createPowersLab,
};

export function createInteractive(type, root, config, hooks) {
  const create = REGISTRY[type];
  if (!create) throw new Error(`Unknown interactive: ${type}`);
  return create(root, config, hooks);
}

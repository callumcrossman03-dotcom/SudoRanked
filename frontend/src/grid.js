// A grid is a flat array of 81 numbers, row by row; 0 means blank.

export function withCell(grid, index, value) {
  const next = [...grid];
  next[index] = value;
  return next;
}

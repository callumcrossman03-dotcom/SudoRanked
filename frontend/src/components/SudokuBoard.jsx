import { useRef } from "react";
import "./SudokuBoard.css";

const ARROW_STEPS = { ArrowUp: -9, ArrowDown: 9, ArrowLeft: -1, ArrowRight: 1 };
const ERASE_KEYS = ["Backspace", "Delete", "0"];

/**
 * givens: length-81 array, 0 = blank. Cells with a nonzero given are fixed.
 * value: length-81 array representing the player's current working grid.
 * onChange(index, newValue): called when an editable cell changes.
 * incorrectCells: optional array of indices to mark red (practice mode feedback).
 * locked: if true, no cell is editable (e.g. after a correct submission).
 */
export default function SudokuBoard({ givens, value, onChange, incorrectCells = [], locked = false }) {
  const incorrectSet = new Set(incorrectCells);
  const inputs = useRef([]);

  // Focus the next editable cell in the arrow's direction, skipping givens.
  function moveFocus(index, key) {
    const step = ARROW_STEPS[key];
    const sameRowOnly = Math.abs(step) === 1;
    for (let next = index + step; next >= 0 && next < 81; next += step) {
      if (sameRowOnly && Math.floor(next / 9) !== Math.floor(index / 9)) return;
      if (givens[next] === 0) {
        inputs.current[next].focus();
        return;
      }
    }
  }

  function handleKeyDown(event, index) {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.key in ARROW_STEPS) {
      moveFocus(index, event.key);
    } else if (/^[1-9]$/.test(event.key)) {
      onChange(index, Number(event.key)); // typing replaces what was there
    } else if (ERASE_KEYS.includes(event.key)) {
      onChange(index, 0);
    } else {
      return; // leave Tab and friends to the browser
    }
    event.preventDefault();
  }

  // Phone keyboards often don't say which key was pressed, so handle the
  // resulting text as well.
  function handleInput(index, raw) {
    if (raw === "") {
      onChange(index, 0);
      return;
    }
    const digits = [...raw.replace(/[^1-9]/g, "")].map(Number);
    // If the cell already had a digit, keep whichever one is new.
    const added = digits.find((digit) => digit !== value[index]) ?? digits[0];
    if (added) onChange(index, added);
  }

  return (
    <div className="sudoku-board" role="grid" aria-label="Sudoku puzzle">
      {value.map((cellValue, index) => {
        const isGiven = givens[index] !== 0;
        const row = Math.floor(index / 9);
        const col = index % 9;
        const classes = [
          "sudoku-cell",
          isGiven ? "given" : "editable",
          incorrectSet.has(index) ? "incorrect" : "",
          col % 3 === 0 ? "box-left" : "",
          col === 8 ? "box-right" : "",
          row % 3 === 0 ? "box-top" : "",
          row === 8 ? "box-bottom" : "",
        ]
          .filter(Boolean)
          .join(" ");

        return isGiven ? (
          <div key={index} className={classes} role="gridcell" aria-readonly="true">
            {cellValue}
          </div>
        ) : (
          <input
            key={index}
            ref={(element) => {
              inputs.current[index] = element;
            }}
            className={classes}
            role="gridcell"
            inputMode="numeric"
            value={cellValue === 0 ? "" : String(cellValue)}
            disabled={locked}
            onKeyDown={(e) => handleKeyDown(e, index)}
            onChange={(e) => handleInput(index, e.target.value)}
            aria-label={`Row ${row + 1}, column ${col + 1}`}
          />
        );
      })}
    </div>
  );
}

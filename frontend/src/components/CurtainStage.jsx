import "./CurtainStage.css";

// Theater curtains over the daily board. The server doesn't send the numbers
// until the clock has started, so there is nothing behind them to peek at.
export default function CurtainStage({ open, children }) {
  return (
    <div className={"curtain-stage" + (open ? " open" : "")}>
      {children ?? <div className="sudoku-board curtain-placeholder" aria-hidden="true" />}
      <div className="curtain-panel curtain-left" aria-hidden="true" />
      <div className="curtain-panel curtain-right" aria-hidden="true" />
    </div>
  );
}

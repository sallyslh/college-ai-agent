interface CompareBarProps {
  count: number;
  onCompare: () => void;
  onCancel: () => void;
}

export default function CompareBar({ count, onCompare, onCancel }: CompareBarProps) {
  return (
    <div className="compare-bar">
      <span className="compare-bar-count">{count} selected</span>
      <div className="compare-bar-actions">
        <button type="button" className="compare-bar-cancel" onClick={onCancel}>
          Cancel
        </button>
        <button
          type="button"
          className="compare-bar-compare"
          onClick={onCompare}
          disabled={count < 2}
        >
          Compare
        </button>
      </div>
    </div>
  );
}

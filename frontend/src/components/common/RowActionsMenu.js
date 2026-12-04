import React, { useEffect, useRef, useState } from 'react';
import { EllipsisHorizontalIcon } from '@heroicons/react/20/solid';

const TONE_CLASSES = {
  default: 'text-gray-700 hover:bg-gray-50',
  danger: 'text-red-600 hover:bg-red-50',
};

// Hidden until the row is hovered/focused, then reveals a single kebab
// trigger that opens a dropdown -- replaces a row of always-visible text
// links, which gets noisy repeated down every row of a long table.
const PLACEMENT_CLASSES = {
  bottom: 'right-0 mt-1',
  right: 'left-full -top-1 ml-1.5',
};

const RowActionsMenu = ({ actions = [], alwaysVisible = false, placement = 'bottom', compact = false }) => {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const closeOnOutsideClick = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('mousedown', closeOnOutsideClick);
    return () => document.removeEventListener('mousedown', closeOnOutsideClick);
  }, [open]);

  const visibleActions = actions.filter(Boolean);
  if (visibleActions.length === 0) return null;

  return (
    <div
      ref={ref}
      className={`relative inline-block transition-opacity ${
        alwaysVisible ? 'opacity-100' : 'opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 data-[open=true]:opacity-100'
      }`}
      data-open={open}
    >
      <button
        type="button"
        onClick={(e) => { e.stopPropagation(); setOpen((v) => !v); }}
        aria-label="Row actions"
        aria-haspopup="menu"
        aria-expanded={open}
        className="p-1.5 rounded-md text-gray-400 hover:text-gray-700 hover:bg-gray-100 transition-colors"
      >
        <EllipsisHorizontalIcon className="w-5 h-5" />
      </button>

      {open && (
        <div
          role="menu"
          onClick={(e) => e.stopPropagation()}
          className={`absolute z-20 rounded-xl bg-white shadow-lg shadow-gray-200/60 ${
            PLACEMENT_CLASSES[placement]
          } ${compact ? 'w-28 py-0' : 'w-44 py-1'}`}
        >
          {visibleActions.map((action) => (
            <button
              key={action.label}
              type="button"
              role="menuitem"
              disabled={action.disabled}
              onClick={() => { setOpen(false); action.onClick(); }}
              className={`w-full text-left font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:bg-transparent ${
                compact ? 'px-2 py-1 text-xs' : 'px-3 py-2 text-sm'
              } ${TONE_CLASSES[action.tone || 'default']}`}
            >
              {action.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};

export default RowActionsMenu;

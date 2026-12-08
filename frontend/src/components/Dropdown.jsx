import { useEffect, useId, useRef, useState } from 'react';

export default function Dropdown({
  label,
  value,
  options,
  onChange,
  placeholder = 'Select an option',
}) {
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const wrapperRef = useRef(null);
  const labelId = useId();

  const normalized = options.map((opt) =>
    typeof opt === 'object' ? opt : { label: opt, value: opt }
  );

  const selectedIndex = normalized.findIndex((opt) => opt.value === value);
  const displayLabel = selectedIndex >= 0 ? normalized[selectedIndex].label : placeholder;

  useEffect(() => {
    function handleClickOutside(e) {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  function selectOption(index) {
    const opt = normalized[index];
    if (!opt) return;
    onChange(opt.value);
    setOpen(false);
  }

  function handleKeyDown(e) {
    if (e.key === 'Escape') {
      setOpen(false);
      return;
    }

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (!open) {
        setOpen(true);
        setActiveIndex(selectedIndex >= 0 ? selectedIndex : 0);
      } else {
        setActiveIndex((prev) => (prev + 1) % normalized.length);
      }
      return;
    }

    if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (!open) {
        setOpen(true);
        setActiveIndex(selectedIndex >= 0 ? selectedIndex : normalized.length - 1);
      } else {
        setActiveIndex((prev) => (prev - 1 + normalized.length) % normalized.length);
      }
      return;
    }

    if (e.key === 'Enter' || e.key === ' ') {
      if (open && activeIndex >= 0) {
        e.preventDefault();
        selectOption(activeIndex);
      }
    }
  }

  return (
    <div ref={wrapperRef} className="relative w-full" onKeyDown={handleKeyDown}>
      <span id={labelId} className="mb-1 block text-sm font-medium text-[#3b2418]">
        {label}
      </span>

      <button
        type="button"
        aria-labelledby={labelId}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => {
          setOpen((prev) => {
            const next = !prev;
            if (next) setActiveIndex(selectedIndex >= 0 ? selectedIndex : 0);
            return next;
          });
        }}
        className="flex min-h-[44px] w-full cursor-pointer items-center justify-between rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 px-3 py-2 text-left text-sm text-[#3b2418] focus:border-[#3b2418] focus:outline-none"
      >
        <span className="truncate">{displayLabel}</span>
        <span className="ml-2 text-xs text-[#3b2418]/70">{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <ul
          role="listbox"
          aria-labelledby={labelId}
          className="absolute right-0 left-0 z-50 mt-1 max-h-60 overflow-y-auto rounded-md border border-[#3b2418]/20 bg-[#faf5ec] p-1 shadow-md"
        >
          {normalized.map((opt, index) => {
            const isSelected = opt.value === value;
            const isActive = index === activeIndex;

            return (
              <li key={opt.value} role="option" aria-selected={isSelected}>
                <button
                  type="button"
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => selectOption(index)}
                  className={`block min-h-[44px] w-full cursor-pointer rounded-md px-3 py-2 text-left text-sm text-[#3b2418] ${
                    isSelected
                      ? 'bg-[#f2e8da] font-semibold'
                      : isActive
                        ? 'bg-[#f2e8da]/70'
                        : 'hover:bg-[#f2e8da]/60'
                  }`}
                >
                  {opt.label}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
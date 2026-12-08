import { useEffect, useRef, useState } from 'react';

export default function Dropdown({ label, value, options, onChange, placeholder = 'Select an option' }) {
  const [open, setOpen] = useState(false);
  const wrapperRef = useRef(null);

  // Close when clicking outside or pressing Escape
  useEffect(() => {
    function handleClickOutside(e) {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setOpen(false);
      }
    }
    function handleKeyDown(e) {
      if (e.key === 'Escape') setOpen(false);
    }

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  const selectedOption = options.find((opt) =>
    typeof opt === 'object' ? opt.value === value : opt === value
  );
  const displayLabel = selectedOption
    ? typeof selectedOption === 'object'
      ? selectedOption.label
      : selectedOption
    : placeholder;

  return (
    <div ref={wrapperRef} className="relative w-full">
      <label className="mb-1 block text-sm font-medium text-[#3b2418]">
        {label}
      </label>

      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        className="flex min-h-[44px] w-full cursor-pointer items-center justify-between rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 px-3 py-2 text-left text-sm text-[#3b2418] focus:border-[#3b2418] focus:outline-none"
      >
        <span className="truncate">{displayLabel}</span>
        <span className="ml-2 text-xs text-[#3b2418]/70">{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <ul
          role="listbox"
          className="absolute right-0 left-0 z-50 mt-1 max-h-60 overflow-y-auto rounded-md border border-[#3b2418]/20 bg-[#faf5ec] p-1 shadow-md"
        >
          {options.map((opt) => {
            const optValue = typeof opt === 'object' ? opt.value : opt;
            const optLabel = typeof opt === 'object' ? opt.label : opt;
            const isSelected = optValue === value;

            return (
              <li key={optValue}>
                <button
                  type="button"
                  onClick={() => {
                    onChange(optValue);
                    setOpen(false);
                  }}
                  className={`block min-h-[44px] w-full cursor-pointer rounded-md px-3 py-2 text-left text-sm text-[#3b2418] ${
                    isSelected ? 'bg-[#f2e8da] font-semibold' : 'hover:bg-[#f2e8da]/60'
                  }`}
                >
                  {optLabel}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
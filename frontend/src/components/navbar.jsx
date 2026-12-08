import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

const NAV_TABS = [
  { label: 'Home', path: '/' },
  { label: 'Predict', path: '/predict' },
  { label: 'Results', path: '/results' },
  { label: 'About Us', path: '/about' },
  { label: 'Contact Us', path: '/contact' },
];

export default function Navbar() {
  const tabsRef = useRef(null);
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  // Listen for Sakuga Tabs "change" event and navigate to the selected route
  useEffect(() => {
    const el = tabsRef.current;
    if (!el) return;

    function handleTabChange(e) {
      const nextPath = e.detail?.value;
      if (nextPath && nextPath !== location.pathname) {
        navigate(nextPath);
      }
    }

    el.addEventListener('change', handleTabChange);
    return () => {
      el.removeEventListener('change', handleTabChange);
    };
  }, [navigate, location.pathname]);

  // Keep Sakuga Tabs selected index in sync with the current URL (including Back/Forward)
  useEffect(() => {
    const el = tabsRef.current;
    if (!el) return;

    const currentIndex = NAV_TABS.findIndex((tab) => tab.path === location.pathname);
    if (currentIndex !== -1 && el.selected !== currentIndex) {
      el.selected = currentIndex;
    }
  }, [location.pathname]);

  // Close mobile menu whenever the route changes
  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname]);

  function handleMobileNavigate(path) {
    setMenuOpen(false);
    navigate(path);
  }

  return (
    <header className="w-full border-b border-[#3b2418]/20 bg-[#f2e8da]">
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
        {/* Brand / Home link */}
        <button
          type="button"
          onClick={() => navigate('/')}
          className="cursor-pointer text-left text-base font-bold tracking-tight text-[#3b2418] sm:text-lg"
        >
          Turnaround Predictor
        </button>

        {/* Desktop & Tablet: Sakuga Tabs */}
        <div className="hidden md:block">
          <sakuga-tabs ref={tabsRef} label="Main navigation">
            {NAV_TABS.map((tab) => (
              <option key={tab.path} value={tab.path}>
                {tab.label}
              </option>
            ))}
          </sakuga-tabs>
        </div>

        {/* Mobile: Menu button + overlay dropdown */}
        <div className="relative md:hidden">
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-expanded={menuOpen}
            aria-label="Toggle navigation menu"
            className="min-h-[44px] cursor-pointer rounded-md border border-gray-400 bg-[#e8eaed] px-4 py-2 text-sm font-medium text-[#3b2418]"
          >
            {menuOpen ? 'Close' : 'Menu'}
          </button>

          {menuOpen && (
            <div className="absolute right-0 z-50 mt-2 w-48 rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-2 shadow-md">
              {NAV_TABS.map((tab) => {
                const isActive = location.pathname === tab.path;
                return (
                  <button
                    key={tab.path}
                    type="button"
                    onClick={() => handleMobileNavigate(tab.path)}
                    className={`block min-h-[44px] w-full cursor-pointer rounded-md px-3 py-2 text-left text-sm text-[#3b2418] ${
                      isActive ? 'bg-[#f2e8da] font-semibold' : 'hover:bg-[#f2e8da]/60'
                    }`}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </nav>
    </header>
  );
}
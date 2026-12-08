import { Link } from 'react-router-dom';

export default function Landing() {
  return (
    <section className="relative flex min-h-[calc(100vh-69px)] w-full flex-col justify-between overflow-hidden bg-[#f2e8da] px-4 py-8 text-[#3b2418] sm:px-8 md:py-12">
      {/* Full-bleed curved backdrop starting from the middle of the car to the right edge */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-40 bottom-[-120px] z-0 h-[380px] w-[380px] rounded-full bg-[#3b2418]/15 sm:-right-32 sm:h-[460px] sm:w-[460px] md:top-1/2 md:-right-[16vw] md:bottom-auto md:h-[135vh] md:w-[50vw] md:-translate-y-1/2"
      />

      {/* Main 2-column hero */}
      <div className="relative z-10 mx-auto grid w-full max-w-6xl flex-1 grid-cols-1 items-center gap-10 md:grid-cols-2">
        {/* Left column: Badge, Serif Headline, and CTA Button */}
        <div>
          <span className="inline-block rounded-sm bg-[#3b2418] px-3 py-1 text-xs font-semibold tracking-widest text-[#f2e8da] uppercase">
            VEHICLE PRICE PREDICTION
          </span>

          <h1 className="mt-4 font-serif text-4xl leading-tight font-normal tracking-tight text-[#3b2418] sm:text-5xl md:text-6xl">
            HOW FAST WILL
            <br />
            YOUR VEHICLE
            <br />
            SELL NEXT
          </h1>

          <div className="mt-6">
            <Link
              to="/predict"
              className="inline-flex min-h-[44px] items-center justify-center rounded-md border border-[#3b2418] bg-[#3b2418] px-6 py-2.5 text-sm font-semibold text-[#f2e8da] transition-colors duration-200 hover:bg-[#f2e8da] hover:text-[#3b2418] sm:text-base"
            >
              Predict Turnaround Time
            </Link>
          </div>
        </div>

        {/* Right column: Floating accent dots + Transparent car overlapping the curve */}
        <div className="relative flex w-full items-center justify-center py-6">
          <span
            aria-hidden="true"
            className="pointer-events-none absolute top-4 left-6 z-0 h-2.5 w-2.5 rounded-full bg-[#3b2418]/30 sm:left-10"
          />
          <span
            aria-hidden="true"
            className="pointer-events-none absolute bottom-4 left-12 z-0 h-3.5 w-3.5 rounded-full bg-[#3b2418]/25 sm:left-20"
          />
          <span
            aria-hidden="true"
            className="pointer-events-none absolute right-6 bottom-2 z-0 h-2.5 w-2.5 rounded-full bg-[#3b2418]/30"
          />

          <img
            src="/hero-car.png"
            alt="Used vehicle"
            className="relative z-10 h-auto w-full max-w-xs object-contain sm:max-w-sm md:max-w-lg"
          />
        </div>
      </div>
    </section>
  );
}
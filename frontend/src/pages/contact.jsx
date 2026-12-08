import { useEffect, useState } from 'react';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const RECEIVER_EMAIL = 'xettrianush@gmail.com';

// Fallback coordinates: Lambton College, Sarnia, ON
const DEFAULT_COORDS = { lat: 42.9765, lng: -82.3469 };

function buildOsmEmbedUrl(lat, lng) {
  const delta = 0.01;
  const bbox = `${lng - delta},${lat - delta},${lng + delta},${lat + delta}`;
  return `https://www.openstreetmap.org/export/embed.html?bbox=${bbox}&layer=mapnik&marker=${lat},${lng}`;
}

export default function Contact() {
  const [form, setForm] = useState({ name: '', email: '', message: '' });
  const [error, setError] = useState('');
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);

  const [coords, setCoords] = useState(DEFAULT_COORDS);
  const [locationStatus, setLocationStatus] = useState('Locating...');

  // Request user's live location for the free OpenStreetMap embed
  useEffect(() => {
    if (!navigator.geolocation) {
      setLocationStatus('Showing default location (Lambton College)');
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setCoords({
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
        });
        setLocationStatus('Showing your current location');
      },
      () => {
        setLocationStatus('Showing default location (Lambton College)');
      }
    );
  }, []);

  function handleChange(e) {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    if (error) setError('');
  }

  async function handleSubmit(e) {
    e.preventDefault();
    const trimmedEmail = form.email.trim();

    if (!form.name.trim() || !trimmedEmail || !form.message.trim()) {
      setError('Please fill in your name, email address, and message.');
      return;
    }
    if (!EMAIL_REGEX.test(trimmedEmail)) {
      setError('Please enter a valid email address (for example: name@example.com).');
      return;
    }

    setSending(true);
    setError('');
    setSent(false);

    try {
      const response = await fetch(`https://formsubmit.co/ajax/${RECEIVER_EMAIL}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          name: form.name.trim(),
          email: trimmedEmail,
          message: form.message.trim(),
          _subject: 'New Contact Message — Car Sale Turnaround-Time Predictor',
        }),
      });

      if (!response.ok) {
        throw new Error('Could not send your message. Please try again.');
      }

      setSent(true);
      setForm({ name: '', email: '', message: '' });
    } catch (err) {
      setError(err.message || 'Something went wrong while sending your message.');
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="w-full bg-[#f2e8da] text-[#3b2418]">
      {/* Top header */}
      <div className="mx-auto max-w-6xl px-4 pt-12 pb-16 sm:px-8">
        <h1 className="font-serif text-4xl font-bold tracking-wide text-[#3b2418] uppercase sm:text-5xl">
          Contact Us
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#3b2418]/80">
          Have questions about the Car Sale Turnaround-Time Predictor or our Lambton College group project? Reach out using the details below or send us a message directly.
        </p>
      </div>

      {/* Middle band: overlapping dark info card on the left + Send A Message form on the right */}
      <div className="relative bg-[#2b1a11] text-[#f2e8da]">
        <div className="mx-auto grid max-w-6xl grid-cols-1 gap-8 px-4 py-10 sm:px-8 md:grid-cols-12 md:py-12">
          {/* Left overlapping info card */}
          <div className="rounded-lg bg-[#3b2418] p-6 text-[#f2e8da] shadow-lg md:col-span-5 md:-mt-20 md:p-8">
            <div className="space-y-5 text-sm">
              <div>
                <h2 className="text-xs font-semibold tracking-wider text-[#f2e8da]/70 uppercase">
                  Location
                </h2>
                <p className="mt-1">1457 London Rd, Sarnia, ON N7S 6K4</p>
              </div>

              <div>
                <h2 className="text-xs font-semibold tracking-wider text-[#f2e8da]/70 uppercase">
                  Phone
                </h2>
                <p className="mt-1">+1 (613) 000-000</p>
              </div>

              <div>
                <h2 className="text-xs font-semibold tracking-wider text-[#f2e8da]/70 uppercase">
                  Email
                </h2>
                <p className="mt-1 break-all">{RECEIVER_EMAIL}</p>
              </div>

              <div>
                <h2 className="text-xs font-semibold tracking-wider text-[#f2e8da]/70 uppercase">
                  Open Hours
                </h2>
                <ul className="mt-1 space-y-0.5 text-xs text-[#f2e8da]/90">
                  <li>Mon – Fri: 9:00 AM – 5:00 PM</li>
                  <li>Sat – Sun: Closed</li>
                </ul>
              </div>
            </div>
          </div>

          {/* Right form column */}
          <div className="md:col-span-7 md:pl-4">
            <h2 className="text-xl font-bold text-[#f2e8da]">Send A Message</h2>

            <form onSubmit={handleSubmit} className="mt-4 space-y-4">
              <div>
                <label htmlFor="contact-name" className="sr-only">
                  Name
                </label>
                <input
                  id="contact-name"
                  name="name"
                  type="text"
                  value={form.name}
                  onChange={handleChange}
                  placeholder="Name"
                  className="min-h-[44px] w-full rounded-md border border-[#f2e8da]/25 bg-[#f2e8da]/10 px-3 py-2 text-sm text-[#f2e8da] placeholder-[#f2e8da]/60 focus:border-[#f2e8da] focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="contact-email" className="sr-only">
                  Email Address
                </label>
                <input
                  id="contact-email"
                  name="email"
                  type="email"
                  value={form.email}
                  onChange={handleChange}
                  placeholder="Email Address"
                  className="min-h-[44px] w-full rounded-md border border-[#f2e8da]/25 bg-[#f2e8da]/10 px-3 py-2 text-sm text-[#f2e8da] placeholder-[#f2e8da]/60 focus:border-[#f2e8da] focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="contact-message" className="sr-only">
                  Message
                </label>
                <textarea
                  id="contact-message"
                  name="message"
                  rows={4}
                  value={form.message}
                  onChange={handleChange}
                  placeholder="Message"
                  className="w-full rounded-md border border-[#f2e8da]/25 bg-[#f2e8da]/10 px-3 py-2 text-sm text-[#f2e8da] placeholder-[#f2e8da]/60 focus:border-[#f2e8da] focus:outline-none"
                />
              </div>

              {error && (
                <p className="rounded-md border border-red-300/40 bg-red-900/40 px-3 py-2 text-xs text-red-100">
                  {error}
                </p>
              )}

              {sent && (
                <p className="rounded-md border border-green-300/40 bg-green-900/40 px-3 py-2 text-xs text-green-100">
                  Message sent! We will get back to you soon.
                </p>
              )}

              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={sending}
                  className="min-h-[44px] rounded-md border border-[#f2e8da] bg-[#f2e8da] px-6 py-2 text-xs font-bold tracking-wider text-[#3b2418] uppercase transition-colors duration-200 hover:bg-transparent hover:text-[#f2e8da] disabled:opacity-60"
                >
                  {sending ? 'Sending...' : 'Send Message'}
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>

      {/* Bottom full-width real map (OpenStreetMap, free, no API key) */}
      <div className="w-full border-t border-[#3b2418]/20 bg-[#faf5ec]">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-2 text-xs text-[#3b2418]/75 sm:px-8">
          <span>Map</span>
          <span>{locationStatus}</span>
        </div>
        <iframe
          title="Location Map"
          src={buildOsmEmbedUrl(coords.lat, coords.lng)}
          className="h-72 w-full border-0 sm:h-80 md:h-96"
          loading="lazy"
        />
      </div>
    </section>
  );
}
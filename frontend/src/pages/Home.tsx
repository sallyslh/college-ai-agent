import { Link } from "react-router-dom";

export default function Home() {
  return (
    <>
      <section className="hero">
        <div
          className="hero-blob"
          style={{
            width: 280,
            height: 280,
            background: "#DCE7FF",
            borderRadius: "42% 58% 63% 37% / 47% 40% 60% 53%",
            top: -60,
            left: "4%",
            opacity: 0.9,
          }}
        />
        <div
          className="hero-blob"
          style={{
            width: 220,
            height: 220,
            background: "#FCE1EE",
            borderRadius: "60% 40% 45% 55% / 55% 60% 40% 45%",
            bottom: -40,
            left: "10%",
            opacity: 0.85,
          }}
        />
        <div
          className="hero-blob"
          style={{
            width: 250,
            height: 250,
            background: "#ECE3FF",
            borderRadius: "50% 50% 40% 60% / 45% 55% 45% 55%",
            top: -30,
            right: "3%",
            opacity: 0.9,
          }}
        />
        <div
          className="hero-blob"
          style={{
            width: 190,
            height: 190,
            background: "#DEF5E9",
            borderRadius: "45% 55% 60% 40% / 50% 45% 55% 50%",
            bottom: -50,
            right: "12%",
            opacity: 0.85,
          }}
        />
        <div className="hero-inner">
          <div className="hero-eyebrow">Beirut &middot; Mount Lebanon &middot; Bekaa</div>
          <h1 className="hero-title">CIS College</h1>
          <p className="hero-tagline">Where curiosity turns into a career.</p>
          <p className="hero-sub">
            Ask our AI Advisor anything, or take a two-minute quiz -- however you like to decide,
            we'll help you land on the right course.
          </p>
          <div className="hero-ctas">
            <Link to="/quiz" className="btn-primary">
              Find my course
            </Link>
            <Link to="/chat" className="btn-ghost">
              Talk to the AI Advisor
            </Link>
          </div>
        </div>
      </section>

      <section className="page-section">
        <div className="page-section-inner">
          <div className="page-section-head">
            <div className="page-section-eyebrow">However you like to decide</div>
            <h2 className="page-title">Three ways to find your course.</h2>
            <p className="page-subtitle">
              A real conversation, a two-minute quiz, or the full catalog -- pick whichever fits
              how you like to decide.
            </p>
          </div>
          <div className="home-links">
            <Link to="/chat" className="btn-ghost">
              Talk to the AI Advisor
            </Link>
            <Link to="/quiz" className="btn-ghost">
              Take the quiz
            </Link>
            <Link to="/explore" className="btn-ghost">
              Explore courses
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}


import { useEffect, useMemo, useState } from "react";

import {
  getDashboard,
  getGmailLoginUrl,
  getMessage,
  getReportPdf,
  login,
} from "./api";


function RiskBadge({ level }) {
  const value = (level || "Unknown").toLowerCase();

  return (
    <span className={`badge ${value}`}>
      {level || "Unknown"}
    </span>
  );
}


function StatCard({ label, value }) {
  return (
    <div className="stat-card">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}


// ============================================================
// LOGIN COMPONENT
// ============================================================

function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (event) => {
    event.preventDefault();

    setError("");
    setLoading(true);

    try {
      const data = await login(username, password);

      localStorage.setItem(
        "emailshieldai_token",
        data.access_token
      );

      onLogin();

    } catch (err) {
      setError(err.message);

    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={submit}>

        <div className="brand-mark">E</div>

        <h1>EmailShieldAI</h1>

        <p>Secure email analysis and threat detection.</p>

        <label>Username or email</label>

        <input
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          required
        />

        <label>Password</label>

        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        {error && (
          <div className="error">{error}</div>
        )}

        <button className="primary" disabled={loading}>
          {loading ? "Signing in..." : "Sign in"}
        </button>

      </form>
    </main>
  );
}


// ============================================================
// DASHBOARD COMPONENT
// ============================================================

function Dashboard({ onLogout }) {
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);


  // ----------------------------------------------------------
  // AUTHENTICATED PDF REPORT
  // ----------------------------------------------------------

  const openPdfReport = async (reportId) => {
    // Open a window immediately to avoid popup blocking.
    const pdfWindow = window.open("", "_blank");

    try {
      setError("");

      const blob = await getReportPdf(reportId);

      if (blob.type !== "application/pdf") {
        throw new Error(
          "Server did not return a valid PDF."
        );
      }

      const pdfUrl = URL.createObjectURL(blob);

      if (pdfWindow) {
        pdfWindow.location.href = pdfUrl;
      } else {
        const link = document.createElement("a");

        link.href = pdfUrl;
        link.download = `email-security-report-${reportId}.pdf`;

        document.body.appendChild(link);

        link.click();
        link.remove();
      }

      setTimeout(() => {
        URL.revokeObjectURL(pdfUrl);
      }, 120000);

    } catch (err) {
      if (pdfWindow && !pdfWindow.closed) {
        pdfWindow.close();
      }

      setError(`PDF report error: ${err.message}`);
    }
  };


  // ----------------------------------------------------------
  // LOAD DASHBOARD
  // ----------------------------------------------------------

  const load = async () => {
    setLoading(true);
    setError("");

    try {
      const result = await getDashboard(10);
      setData(result);

    } catch (err) {
      setError(err.message);

    } finally {
      setLoading(false);
    }
  };


  useEffect(() => {
    load();
  }, []);


  // ----------------------------------------------------------
  // DASHBOARD STATISTICS
  // ----------------------------------------------------------

  const stats = useMemo(() => {
    const messages = data?.messages || [];

    return {
      total: messages.length,

      safe: messages.filter(
        (m) =>
          (m.risk_level || "").toLowerCase() === "safe"
      ).length,

      suspicious: messages.filter(
        (m) =>
          (m.risk_level || "").toLowerCase() === "suspicious"
      ).length,

      // Count both phishing and dangerous as dangerous.
      dangerous: messages.filter((m) =>
        ["dangerous", "phishing"].includes(
          (m.risk_level || "").toLowerCase()
        )
      ).length,

      spam: messages.filter(
        (m) =>
          (m.spam_classification || "").toLowerCase() === "spam"
      ).length,
    };
  }, [data]);


  // ----------------------------------------------------------
  // OPEN EMAIL DETAILS
  // ----------------------------------------------------------

  const openMessage = async (item) => {
    setSelected(item);
    setMessage(null);
    setError("");

    try {
      const result = await getMessage(item.id);
      setMessage(result);

    } catch (err) {
      setError(err.message);
    }
  };


  // ----------------------------------------------------------
  // CONNECT GMAIL
  // ----------------------------------------------------------

  const connectGmail = async () => {
    try {
      const result = await getGmailLoginUrl();

      window.location.href = result.authorization_url;

    } catch (err) {
      setError(err.message);
    }
  };


  if (loading) {
    return (
      <div className="page-center">
        Loading security dashboard...
      </div>
    );
  }


  // ==========================================================
  // DASHBOARD UI
  // ==========================================================

  return (
    <div className="app-shell">

      {/* HEADER */}

      <header className="topbar">

        <div>
          <div className="logo">EmailShieldAI</div>
          <small>Gmail Security Dashboard</small>
        </div>

        <div className="actions">

          <button
            onClick={connectGmail}
            className="secondary"
          >
            Connect Gmail
          </button>

          <button
            onClick={load}
            className="secondary"
          >
            Refresh
          </button>

          <button
            onClick={onLogout}
            className="ghost"
          >
            Logout
          </button>

        </div>

      </header>


      <main className="content">

        {error && (
          <div className="error banner">
            {error}
          </div>
        )}


        {/* CONNECTED ACCOUNT */}

        <section className="account-card">

          <div>
            <span className="eyebrow">
              CONNECTED ACCOUNT
            </span>

            <h2>
              {data?.account?.email ||
                "No Gmail account connected"}
            </h2>

            <p>
              Provider: {data?.account?.provider || "Gmail"}
            </p>
          </div>

          <span className="connected">
            ● Connected
          </span>

        </section>


        {/* STATISTICS */}

        <section className="stats-grid">

          <StatCard
            label="Emails scanned"
            value={stats.total}
          />

          <StatCard
            label="Safe"
            value={stats.safe}
          />

          <StatCard
            label="Suspicious"
            value={stats.suspicious}
          />

          <StatCard
            label="Dangerous"
            value={stats.dangerous}
          />

          <StatCard
            label="Spam"
            value={stats.spam}
          />

        </section>


        {/* ANALYZED EMAILS */}

        <section className="panel">

          <div className="panel-heading">

            <div>
              <span className="eyebrow">
                INBOX SECURITY
              </span>

              <h2>Analyzed emails</h2>
            </div>

            <span>
              {data?.count || 0} messages
            </span>

          </div>


          {data?.messages?.length ? (

            <div className="table-wrap">

              <table>

                <thead>
                  <tr>
                    <th>Sender</th>
                    <th>Subject</th>
                    <th>Risk</th>
                    <th>Spam</th>
                    <th>Report</th>
                  </tr>
                </thead>


                <tbody>

                  {data.messages.map((item) => (

                    <tr
                      key={item.id}
                      onClick={() => openMessage(item)}
                    >

                      <td>
                        {item.from || "Unknown sender"}
                      </td>


                      <td>
                        <strong>
                          {item.subject || "(No subject)"}
                        </strong>

                        <small>
                          {item.snippet}
                        </small>
                      </td>


                      <td>
                        <RiskBadge
                          level={item.risk_level}
                        />

                        <div className="score">
                          {item.risk_score}/100
                        </div>
                      </td>


                      <td>
                        <span className="spam-label">
                          {item.spam_classification}
                        </span>
                      </td>


                      {/* AUTHENTICATED PDF BUTTON */}

                      <td>

                        {item.report_id ? (

                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              openPdfReport(item.report_id);
                            }}
                          >
                            PDF
                          </button>

                        ) : (
                          "—"
                        )}

                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          ) : (

            <div className="empty">
              No analyzed Gmail messages found.
            </div>

          )}

        </section>


        {/* SELECTED EMAIL DETAILS */}

        {selected && (

          <section className="panel details">

            <div className="panel-heading">

              <div>
                <span className="eyebrow">
                  EMAIL DETAILS
                </span>

                <h2>
                  {selected.subject || "(No subject)"}
                </h2>
              </div>

              <button
                className="ghost"
                onClick={() => setSelected(null)}
              >
                Close
              </button>

            </div>


            <div className="detail-grid">

              <div>
                <span className="label">From</span>
                <p>{selected.from}</p>
              </div>

              <div>
                <span className="label">Date</span>
                <p>{selected.date}</p>
              </div>

              <div>
                <span className="label">Risk</span>

                <p>
                  <RiskBadge level={selected.risk_level} />
                  &nbsp;
                  {selected.risk_score}/100
                </p>
              </div>

              <div>
                <span className="label">
                  Spam classification
                </span>

                <p>
                  {selected.spam_classification}
                  {" "}
                  ({Math.round(
                    (selected.spam_probability || 0) * 100
                  )}%)
                </p>
              </div>

            </div>


            {/* EMAIL CONTENT */}

            <div className="message-box">

              <span className="label">
                Parsed email
              </span>

              <pre>
                {JSON.stringify(message || {}, null, 2)}
              </pre>

            </div>


            {/* SECOND PDF BUTTON */}

            {selected.report_id && (

              <button
                type="button"
                className="primary inline-button"
                onClick={() =>
                  openPdfReport(selected.report_id)
                }
              >
                View PDF Report
              </button>

            )}

          </section>

        )}

      </main>

    </div>
  );
}


// ============================================================
// MAIN APPLICATION
// ============================================================

export default function App() {

  const [loggedIn, setLoggedIn] = useState(
    Boolean(
      localStorage.getItem("emailshieldai_token")
    )
  );


  if (!loggedIn) {

    return (
      <Login
        onLogin={() => setLoggedIn(true)}
      />
    );

  }


  return (
    <Dashboard

      onLogout={() => {

        localStorage.removeItem(
          "emailshieldai_token"
        );

        setLoggedIn(false);

      }}

    />
  );

}

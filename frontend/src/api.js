const api = async (path, options = {}) => {
  const token = localStorage.getItem("emailshieldai_token");

  const response = await fetch(`/api${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;

    try {
      const data = await response.json();
      detail = data.detail || detail;
    } catch {}

    throw new Error(detail);
  }

  return response.json();
};

// Authenticated PDF download
export const getReportPdf = async (reportId) => {
  const token = localStorage.getItem("emailshieldai_token");

  const response = await fetch(`/api/reports/${reportId}/pdf`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  if (!response.ok) {
    let detail = `PDF request failed (${response.status})`;

    try {
      const data = await response.json();
      detail = data.detail || detail;
    } catch {}

    throw new Error(detail);
  }

  return response.blob();
};

export const login = (username, password) =>
  api("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });

export const getGmailLoginUrl = () => api("/auth/google/login");

export const getDashboard = (maxResults = 10) =>
  api(`/gmail/dashboard?max_results=${maxResults}`);

export const getMessage = (messageId) =>
  api(`/gmail/messages/${encodeURIComponent(messageId)}`);

export const getReport = (reportId) =>
  api(`/reports/${reportId}`);

export default api;

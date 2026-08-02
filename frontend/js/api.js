(function () {
  const API_BASE = "/api/v1";
  const TOKEN_KEY = "supplieriq_access_token";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  function setToken(token) {
    localStorage.setItem(TOKEN_KEY, token);
  }

  function clearToken() {
    localStorage.removeItem(TOKEN_KEY);
  }

  async function request(path, options = {}) {
    const includeAuth = options.auth !== false;
    const fetchOptions = { ...options };
    delete fetchOptions.auth;
    const headers = new Headers(fetchOptions.headers || {});
    const token = getToken();
    if (includeAuth && token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    fetchOptions.headers = headers;
    const response = await fetch(API_BASE + path, fetchOptions);
    const isJson = (response.headers.get("content-type") || "").includes("application/json");
    const payload = isJson ? await response.json() : null;
    if (!response.ok) {
      const message = payload && payload.error ? payload.error.message : "Request failed.";
      const error = new Error(message);
      error.status = response.status;
      error.code = payload && payload.error ? payload.error.code : "REQUEST_FAILED";
      if (response.status === 401 && includeAuth) {
        clearToken();
        window.dispatchEvent(new CustomEvent("supplieriq:unauthorized", { detail: { message } }));
      }
      throw error;
    }
    return payload;
  }

  async function download(path, filename) {
    const headers = new Headers();
    const token = getToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
    const response = await fetch(API_BASE + path, { headers });
    if (!response.ok) {
      if (response.status === 401) {
        clearToken();
        window.dispatchEvent(new CustomEvent("supplieriq:unauthorized", { detail: { message: "Authentication is required." } }));
      }
      throw new Error("Download failed.");
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  window.SupplierIQApi = {
    getToken,
    clearToken,
    downloadSupplierReport(year) {
      return download(`/reports/suppliers.csv${year ? `?year=${encodeURIComponent(year)}` : ""}`, `supplieriq_suppliers_${year || "latest"}.csv`);
    },
    downloadDatasetValidationReport(datasetId) {
      return download(`/reports/datasets/${encodeURIComponent(datasetId)}/validation.csv`, `supplieriq_dataset_${datasetId}_validation.csv`);
    },
    async login(email, password) {
      const payload = await request("/auth/login", {
        method: "POST",
        auth: false,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      setToken(payload.access_token);
      return payload;
    },
    getCurrentUser() {
      return request("/auth/me");
    },
    getDashboardSummary(year) {
      return request(`/dashboard/summary${year ? `?year=${encodeURIComponent(year)}` : ""}`);
    },
    getSuppliers(filters = {}) {
      const params = new URLSearchParams();
      Object.entries(filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "" && value !== "all") params.set(key, value);
      });
      const query = params.toString();
      return request(`/suppliers${query ? "?" + query : ""}`);
    },
    getSupplierDetail(supplierId, year) {
      return request(`/suppliers/${encodeURIComponent(supplierId)}${year ? `?year=${encodeURIComponent(year)}` : ""}`);
    },
    updateSupplierWorkflow(supplierId, payload) {
      return request(`/suppliers/${encodeURIComponent(supplierId)}/workflow`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    },
    listCountryRisks() {
      return request("/countries/risk");
    },
    getCountryRisk(countryName) {
      return request(`/countries/${encodeURIComponent(countryName)}/risk`);
    },
    updateCountryRisk(countryName, payload) {
      return request(`/countries/${encodeURIComponent(countryName)}/risk`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    },
    generateRecommendations(supplierId, year) {
      return request(`/recommendations/suppliers/${encodeURIComponent(supplierId)}/generate${year ? `?year=${encodeURIComponent(year)}` : ""}`, { method: "POST" });
    },
    listRecommendations(filters = {}) {
      const params = new URLSearchParams();
      Object.entries(filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "" && value !== "all") params.set(key, value);
      });
      const query = params.toString();
      return request(`/recommendations${query ? "?" + query : ""}`);
    },
    updateRecommendation(recommendationId, payload) {
      return request(`/recommendations/${encodeURIComponent(recommendationId)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    },
    uploadDataset(file) {
      const body = new FormData();
      body.append("file", file);
      return request("/datasets", { method: "POST", body });
    },
    listDatasets(filters = {}) {
      const params = new URLSearchParams();
      Object.entries(filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") params.set(key, value);
      });
      const query = params.toString();
      return request(`/datasets${query ? "?" + query : ""}`);
    },
    getDatasetValidation(datasetId) {
      return request(`/datasets/${encodeURIComponent(datasetId)}`);
    },
    reviewDataset(datasetId) {
      return request(`/datasets/${encodeURIComponent(datasetId)}/review`);
    },
    analyzeDataset(datasetId) {
      return request(`/datasets/${encodeURIComponent(datasetId)}/analyze`, { method: "POST" });
    },
    deleteDataset(datasetId) {
      return request(`/datasets/${encodeURIComponent(datasetId)}`, { method: "DELETE" });
    },
    listUsers(filters = {}) {
      const params = new URLSearchParams();
      Object.entries(filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") params.set(key, value);
      });
      const query = params.toString();
      return request(`/users${query ? "?" + query : ""}`);
    },
    createUser(payload) {
      return request("/users", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    },
    updateUser(userId, payload) {
      return request(`/users/${encodeURIComponent(userId)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    },
  };
})();

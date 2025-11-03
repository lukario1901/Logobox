const owner = "lukario1901"; // replace with your GitHub username
const repo = "Logobox";
const apiUrl = `https://api.github.com/repos/${owner}/${repo}/releases/latest`;

async function loadRelease() {
  try {
    const res = await fetch(apiUrl);
    if (!res.ok) {
      document.getElementById("version").innerText = "nicht verfügbar";
      return;
    }
    const data = await res.json();
    const version = data.tag_name || data.name || "unknown";
    document.getElementById("version").innerText = version;
    document.getElementById("changelog").innerText = data.body || "Kein Changelog.";
    const assets = data.assets || [];
    let asset = assets.find(a => a.name.endsWith(".exe") || a.name.endsWith(".zip") || a.name.endsWith(".msi"));
    if (asset) {
      const downloadBtn = document.getElementById("downloadBtn");
      downloadBtn.href = asset.browser_download_url;
      downloadBtn.innerText = `Download ${asset.name}`;
      downloadBtn.style.display = "inline-block";
    } else {
      document.getElementById("downloadBtn").style.display = "none";
    }
  } catch (e) {
    document.getElementById("version").innerText = "Fehler";
    console.error(e);
  }
}
loadRelease();

import copy
import json
import os
import sys
import threading


# Primary Hugging Face raw URL for the standalone remote config.
# Can also be overridden via PAWCHIVE_REMOTE_CONFIG_URL env var.
DEFAULT_REMOTE_CONFIG_URL = (
    "https://huggingface.co/datasets/Yuvi9587/Database/resolve/main/remote_config.json"
)

# Embedded fail-safe fallback copy of data/remote_config.json so the app works
# even if Hugging Face, local cache, AND data/remote_config.json are all unavailable.
DEFAULT_REMOTE_CONFIG = {
    "schema_version": 1,
    "file_hosts": {
        "pawchive": [
            "file.pawchive.pw",
            "fox.pawchive.pw",
            "n4.pawchive.pw",
            "n2.pawchive.pw",
            "n1.pawchive.pw",
            "file.pawchive.st",
            "fox.pawchive.st",
        ]
    },
    "platforms": {
        "pawchive": {
            "primary_domain": "pawchive.pw",
            "fallback_domain": "pawchive.st",
            "domains": ["pawchive.pw", "pawchive.st"],
            "website_url": "https://pawchive.pw",
            "file_host": "file.pawchive.pw",
            "fallback_file_hosts": [
                "fox.pawchive.pw",
                "n4.pawchive.pw",
                "n2.pawchive.pw",
                "n1.pawchive.pw",
            ],
            "file_host_fallbacks": {
                "file.pawchive.st": "fox.pawchive.st",
                "file.pawchive.pw": "fox.pawchive.pw",
            },
            "img_host": "img.pawchive.pw",
            "img_fallback_hosts": ["img.kemono.su"],
            "thumbnail_path_prefix": "/thumbnail/data",
            "supported_services": ["patreon", "fanbox", "discord"],
        },
        "kemono": {
            "primary_domain": "kemono.cr",
            "fallback_domain": "kemono.su",
            "default_referer_domain": "kemono.su",
            "domains": ["kemono.cr", "kemono.su", "kemono.party"],
            "img_host": "img.kemono.su",
            "discord_domain": "kemono.cr",
            "subdomain_template": "n{i}.{base_domain}",
            "max_subdomains": 4,
        },
        "coomer": {
            "primary_domain": "coomer.st",
            "fallback_domain": "coomer.su",
            "default_referer_domain": "coomer.su",
            "domains": ["coomer.st", "coomer.su", "coomer.party"],
            "primary_services": [
                "onlyfans",
                "fansly",
                "manyvids",
                "candfans",
                "gumroad",
                "subscribestar",
                "dlsite",
            ],
            "favorites_services": ["onlyfans", "fansly", "manyvids", "candfans"],
            "popup_services": ["onlyfans", "fansly"],
            "subdomain_template": "n{i}.{base_domain}",
            "max_subdomains": 4,
        },
        "discord": {
            "official_api_base": "https://discord.com/api/v10",
        },
    },
    "api": {
        "posts_fields": "id,user,service,title,shared_file,added,published,edited,file,attachments,tags,content",
        "page_size": 50,
        "discord_page_size": 150,
        "endpoints": {
            "creators": "/api/v1/creators",
            "posts": "/api/v1/{service}/{url_type}/{user_id}/posts",
            "posts_no_suffix": "/api/v1/{service}/{url_type}/{user_id}",
            "post": "/api/v1/{service}/{url_type}/{user_id}/post/{post_id}",
            "comments": "/api/v1/{service}/{url_type}/{user_id}/post/{post_id}/comments",
            "revisions": "/api/v1/{service}/{url_type}/{user_id}/post/{post_id}/revisions",
            "profile": "/api/v1/{service}/user/{user_id}/profile",
            "favorites_artists": "/api/v1/account/favorites?type=artist",
            "favorites_posts": "/api/v1/account/favorites?type=post",
            "discord_server": "/api/v1/discord/server/{server_id}",
            "discord_channel": "/api/v1/discord/channel/{channel_id}",
            "icons": "/icons/{service}/{creator_id}",
            "banners": "/banners/{service}/{creator_id}",
        },
        "html_profile_title_regex": "<title>([^<|]+)",
        "html_profile_invalid_titles": [
            "pawchive",
            "kemono",
            "coomer",
            "error",
            "404",
            "not found",
            "untitled",
        ],
    },
    "headers": {
        "browser_user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "discord_user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "pawchive_client_user_agent": "PawchiveClient/1.0.5 (Desktop App)",
        "mega_user_agent": "Kemono-Downloader/1.0",
        "support_user_agent": "Pawchive-Downloader",
        "discord_accept": "text/css",
        "favorites_accept": "application/json, text/css, */*",
    },
    "cloud_hosts": {
        "mega_api_url": "https://g.api.mega.co.nz",
        "gofile_accounts_url": "https://api.gofile.io/accounts",
        "gofile_contents_url_template": "https://api.gofile.io/contents/{content_id}?cache=true&sortField=createTime&sortDirection=1",
        "gdrive_uc_url_template": "https://drive.google.com/uc?export=download&id={file_id}",
        "dropbox_direct_host": "https://dl.dropboxusercontent.com",
    },
    "app_resources": {
        "remote_config_urls": [DEFAULT_REMOTE_CONFIG_URL],
        "patch_json_url": "https://huggingface.co/Yuvi9587/Kemono-Downloader-Patches/raw/main/patch.json",
        "github_releases_api_url": "https://api.github.com/repos/Yuvi9587/Pawchive-Downloader/releases/latest",
        "exe_name": "Pawchive.Downloader.exe",
        "creators_json_fallback_url": "https://media.githubusercontent.com/media/Yuvi9587/Kemono-Downloader/main/data/creators.json",
        "supporters_json_url": "https://huggingface.co/datasets/Yuvi9587/Creators-json/resolve/main/supporters.json",
        "visual_sort_fallback_csv_url": "https://huggingface.co/datasets/Yuvi9587/Database/resolve/main/models/fallback.csv",
        "visual_sort_known_txt_url": "https://huggingface.co/datasets/Yuvi9587/Database/resolve/main/Known.txt",
        "visual_sort_models": {
            "0": {
                "model": "https://huggingface.co/SmilingWolf/wd-vit-tagger-v3/resolve/main/model.onnx",
                "csv": "https://huggingface.co/SmilingWolf/wd-vit-tagger-v3/resolve/main/selected_tags.csv",
            },
            "1": {
                "model": "https://huggingface.co/SmilingWolf/wd-swinv2-tagger-v3/resolve/main/model.onnx",
                "csv": "https://huggingface.co/SmilingWolf/wd-swinv2-tagger-v3/resolve/main/selected_tags.csv",
            },
            "2": {
                "model": "https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3/resolve/main/model.onnx",
                "csv": "https://huggingface.co/SmilingWolf/wd-eva02-large-tagger-v3/resolve/main/selected_tags.csv",
            },
        },
    },
    "links": {
        "pawchive_website": "https://pawchive.pw",
        "github_repo": "https://github.com/Yuvi9587/Pawchive-Downloader",
        "github_issues": "https://github.com/Yuvi9587/Pawchive-Downloader/issues",
        "github_releases": "https://github.com/Yuvi9587/Pawchive-Downloader/releases",
        "about_github_repo": "https://github.com/Yuvi63771/Kemono-Downloader",
        "discord_invite": "https://discord.gg/BqP64XTdJN",
        "kofi": "https://ko-fi.com/yuvi427183",
        "buymeacoffee": "https://buymeacoffee.com/yuvi9587",
        "patreon": "https://www.patreon.com/Yuvi102",
        "instagram": "https://www.instagram.com/uvi.arts/",
    },
    "batch_handlers": {
        "kemono.cr": {
            "name": "Kemono Batch",
            "txt_file": "kemono.txt",
            "url_regex": r"https?://(?:www\.)?kemono\.(?:su|party|cr)/[^/\s]+/user/\d+(?:/post/\d+)?/?",
        },
        "kemono.su": {
            "name": "Kemono Batch",
            "txt_file": "kemono.txt",
            "url_regex": r"https?://(?:www\.)?kemono\.(?:su|party|cr)/[^/\s]+/user/\d+(?:/post/\d+)?/?",
        },
        "pawchive.pw": {
            "name": "Kemono Batch",
            "txt_file": "kemono.txt",
            "url_regex": r"https?://(?:www\.)?pawchive\.(?:pw|st)/[^/\s]+/user/\d+(?:/post/\d+)?/?",
        },
        "coomer.st": {
            "name": "Coomer Batch",
            "txt_file": "coomer.txt",
            "url_regex": r"https?://(?:www\.)?coomer\.(?:su|party|st)/[^/\s]+/user/[^/\s]+(?:/post/\d+)?/?",
        },
        "coomer.su": {
            "name": "Coomer Batch",
            "txt_file": "coomer.txt",
            "url_regex": r"https?://(?:www\.)?coomer\.(?:su|party|st)/[^/\s]+/user/[^/\s]+(?:/post/\d+)?/?",
        },
    },
    "url_patterns": {
        "discord_channel_regex": r"discord\.com/channels/(@me|\d+)/(\d+)",
        "creator_url_regex": r"(?:kemono|coomer|pawchive)[^/]+/([^/]+)/user/([^/?#]+)",
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merges override dict onto a copy of base dict."""
    result = copy.deepcopy(base)
    if not isinstance(override, dict):
        return result
    for key, val in override.items():
        if isinstance(val, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = copy.deepcopy(val)
    return result


def _get_runtime_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _get_resource_dir() -> str:
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):
            return sys._MEIPASS
        exe_dir = os.path.dirname(sys.executable)
        internal_dir = os.path.join(exe_dir, "_internal")
        return internal_dir if os.path.isdir(internal_dir) else exe_dir
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


class RemoteConfigManager:
    """
    Centralized configuration manager with 3-tier resilience:
      1. Live remote JSON fetched asynchronously from Hugging Face (and mirrors)
      2. Locally cached JSON in appdata/remote_config_cache.json
      3. Bundled data/remote_config.json + embedded DEFAULT_REMOTE_CONFIG fallback
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._runtime_dir = _get_runtime_dir()
        self._resource_dir = _get_resource_dir()
        self._bundled_path = os.path.join(self._resource_dir, "data", "remote_config.json")
        self._cache_path = os.path.join(self._runtime_dir, "appdata", "remote_config_cache.json")
        self._override_path = os.path.join(self._runtime_dir, "appdata", "remote_config_override.json")
        self._config = copy.deepcopy(DEFAULT_REMOTE_CONFIG)
        self._source = "embedded_default"
        self._refresh_thread = None
        self._load_local_layers()

    def _read_json_file(self, path: str):
        if not path or not os.path.isfile(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if self._is_valid_config(data):
                return data
        except Exception:
            pass
        return None

    @staticmethod
    def _is_valid_config(data) -> bool:
        """Basic structural sanity check so HTML error pages or corrupt files are rejected."""
        if not isinstance(data, dict):
            return False
        # Must share at least one expected top-level section with the schema
        expected_sections = {"file_hosts", "platforms", "api", "headers", "cloud_hosts", "app_resources", "links"}
        return bool(expected_sections.intersection(data.keys()))

    def _load_local_layers(self):
        with self._lock:
            merged = copy.deepcopy(DEFAULT_REMOTE_CONFIG)
            source = "embedded_default"

            bundled = self._read_json_file(self._bundled_path)
            if bundled:
                merged = _deep_merge(merged, bundled)
                source = "bundled_local"

            cached = self._read_json_file(self._cache_path)
            if cached:
                merged = _deep_merge(merged, cached)
                source = "local_cache"

            override = self._read_json_file(self._override_path)
            if override:
                merged = _deep_merge(merged, override)
                source = "local_override"

            self._config = merged
            self._source = source

    @property
    def source(self) -> str:
        with self._lock:
            return self._source

    def get(self, dot_path: str, default=None):
        """Retrieves a nested value using dot notation (e.g. 'platforms.pawchive.primary_domain')."""
        with self._lock:
            cur = self._config
            for part in dot_path.split("."):
                if isinstance(cur, dict) and part in cur:
                    cur = cur[part]
                else:
                    return copy.deepcopy(default)
            return copy.deepcopy(cur)

    def refresh_sync(self, timeout: int = 6, proxies=None, logger=None) -> bool:
        """
        Fetches the latest config JSON from Hugging Face (or fallback URLs).
        Silently preserves the local/cached config if the network or remote file fails.
        """
        import requests

        env_url = os.environ.get("PAWCHIVE_REMOTE_CONFIG_URL", "").strip()
        raw_urls = []
        if env_url:
            raw_urls.append(env_url)
        configured_urls = self.get("app_resources.remote_config_urls", []) or []
        for u in configured_urls:
            if u and u not in raw_urls:
                raw_urls.append(u)
        if DEFAULT_REMOTE_CONFIG_URL not in raw_urls:
            raw_urls.append(DEFAULT_REMOTE_CONFIG_URL)

        urls = []
        for u in raw_urls:
            u = str(u).strip()
            if not u:
                continue
            if "/blob/" in u:
                for cand in (u.replace("/blob/", "/resolve/", 1), u.replace("/blob/", "/raw/", 1)):
                    if cand not in urls:
                        urls.append(cand)
            else:
                if u not in urls:
                    urls.append(u)

        req_headers = {
            "User-Agent": self.get("headers.support_user_agent", "Pawchive-Downloader"),
            "Accept": "application/json",
            "Cache-Control": "no-cache",
        }

        for url in urls:
            try:
                resp = requests.get(url, headers=req_headers, timeout=timeout, proxies=proxies)
                if resp.status_code != 200:
                    continue
                data = resp.json()
                if not self._is_valid_config(data):
                    continue

                with self._lock:
                    bundled = self._read_json_file(self._bundled_path)
                    base = _deep_merge(DEFAULT_REMOTE_CONFIG, bundled) if bundled else copy.deepcopy(DEFAULT_REMOTE_CONFIG)
                    merged = _deep_merge(base, data)
                    override = self._read_json_file(self._override_path)
                    if override:
                        merged = _deep_merge(merged, override)
                    self._config = merged
                    self._source = f"remote:{url}"

                # Persist cache atomically so future offline runs use latest config
                try:
                    os.makedirs(os.path.dirname(self._cache_path), exist_ok=True)
                    tmp_path = self._cache_path + f".tmp.{os.getpid()}"
                    with open(tmp_path, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2, ensure_ascii=False)
                    os.replace(tmp_path, self._cache_path)
                except Exception:
                    pass

                if logger:
                    logger("ℹ️ Remote configuration synced successfully.")
                return True
            except Exception:
                continue

        if logger:
            logger("ℹ️ Using local fallback configuration (remote config unreachable).")
        return False

    def refresh_async(self, timeout: int = 6, proxies=None, logger=None):
        """Starts a non-blocking background refresh of the remote config."""
        if self._refresh_thread and self._refresh_thread.is_alive():
            return
        self._refresh_thread = threading.Thread(
            target=self.refresh_sync,
            kwargs={"timeout": timeout, "proxies": proxies, "logger": logger},
            name="RemoteConfigRefreshThread",
            daemon=True,
        )
        self._refresh_thread.start()

    # ------------------------------------------------------------------
    # Domain & Platform Helpers
    # ------------------------------------------------------------------

    def get_domain(self, platform: str, kind: str = "primary_domain") -> str:
        val = self.get(f"platforms.{platform}.{kind}")
        if val:
            return str(val).strip()
        defaults = {
            "pawchive": "pawchive.pw",
            "kemono": "kemono.cr",
            "coomer": "coomer.st",
        }
        return defaults.get(platform, "pawchive.pw")

    def get_known_domains(self, platform: str = None) -> list:
        if platform:
            return list(self.get(f"platforms.{platform}.domains", []) or [])
        domains = []
        for plat in ("kemono", "pawchive", "coomer"):
            for d in self.get(f"platforms.{plat}.domains", []) or []:
                if d not in domains:
                    domains.append(d)
        return domains

    def is_known_domain(self, domain: str) -> bool:
        low = (domain or "").lower()
        return any(d.lower() in low for d in self.get_known_domains())

    def identify_platform(self, domain: str) -> str:
        low = (domain or "").lower()
        for plat in ("pawchive", "kemono", "coomer"):
            for d in self.get_known_domains(plat):
                if d.lower() in low:
                    return plat
            if plat in low:
                return plat
        for host in self.get_file_hosts("pawchive"):
            if host.lower() in low:
                return "pawchive"
        return ""

    def get_domain_for_service(self, service_name: str, source_api: str = None, mode: str = "primary") -> str:
        if source_api and "pawchive" in source_api.lower():
            return self.get_domain("pawchive", "primary_domain")
        svc = (service_name or "").lower().strip()
        if mode == "favorites":
            coomer_services = set(self.get("platforms.coomer.favorites_services", []) or [])
            coomer_dom = self.get_domain("coomer", "primary_domain")
            kemono_dom = self.get_domain("kemono", "primary_domain")
        elif mode == "popup":
            coomer_services = set(self.get("platforms.coomer.popup_services", []) or [])
            coomer_dom = self.get_domain("coomer", "fallback_domain")
            kemono_dom = self.get_domain("kemono", "primary_domain")
        else:
            coomer_services = set(self.get("platforms.coomer.primary_services", []) or [])
            coomer_dom = self.get_domain("coomer", "primary_domain")
            kemono_dom = self.get_domain("kemono", "primary_domain")

        if svc in coomer_services:
            return coomer_dom
        return kemono_dom

    def get_supported_platforms(self) -> set:
        svcs = self.get("platforms.pawchive.supported_services", ["patreon", "fanbox", "discord"])
        return {str(s).lower().strip() for s in svcs if s}

    def get_platform_base_url(self, platform: str) -> str:
        dom = self.get_domain(platform, "primary_domain")
        return f"https://{dom}"

    def build_user_url(self, platform_or_domain: str, service: str, user_id: str, post_id: str = None, use_server_for_discord: bool = True) -> str:
        target = (platform_or_domain or "").strip()
        if target in ("pawchive", "kemono", "coomer"):
            if target == "kemono":
                dom = self.get_domain("kemono", "fallback_domain")
            elif target == "coomer":
                dom = self.get_domain("coomer", "fallback_domain")
            else:
                dom = self.get_domain("pawchive", "primary_domain")
        elif "." in target:
            dom = target
        else:
            dom = f"{target}.su" if target else self.get_domain("pawchive", "primary_domain")

        svc = (service or "patreon").lower().strip()
        url_type = "server" if (use_server_for_discord and svc == "discord") else "user"
        if post_id:
            if user_id:
                return f"https://{dom}/{svc}/{url_type}/{user_id}/post/{post_id}"
            return f"https://{dom}/{svc}/post/{post_id}"
        return f"https://{dom}/{svc}/{url_type}/{user_id}"

    # ------------------------------------------------------------------
    # CDN & API Endpoint Helpers
    # ------------------------------------------------------------------

    def get_file_hosts(self, platform: str = "pawchive") -> list:
        """
        Returns ordered list of CDN file hosts for the given platform.
        Supports top-level 'file_hosts' as either {platform: [...]} or a flat [...],
        merged with platforms.<platform>.file_host and fallback_file_hosts.
        """
        raw_fh = self.get("file_hosts")
        candidates = []
        if isinstance(raw_fh, dict):
            plat_list = raw_fh.get(platform, [])
            if isinstance(plat_list, list):
                candidates.extend(plat_list)
        elif isinstance(raw_fh, list) and platform == "pawchive":
            candidates.extend(raw_fh)

        primary = self.get(f"platforms.{platform}.file_host")
        if primary:
            candidates.append(primary)
        fallbacks = self.get(f"platforms.{platform}.fallback_file_hosts", []) or []
        if isinstance(fallbacks, list):
            candidates.extend(fallbacks)

        seen = set()
        result = []
        for h in candidates:
            if not isinstance(h, str):
                continue
            clean = h.strip().removeprefix("https://").removeprefix("http://").strip("/")
            if clean and clean.lower() not in seen:
                seen.add(clean.lower())
                result.append(clean)
        return result

    def get_cdn_file_host(self, platform: str = "pawchive") -> str:
        hosts = self.get_file_hosts(platform)
        if hosts:
            return hosts[0]
        return self.get(f"platforms.{platform}.file_host", "file.pawchive.pw")

    def get_cdn_fallback_hosts(self, platform: str = "pawchive") -> list:
        hosts = self.get_file_hosts(platform)
        if len(hosts) > 1:
            return hosts[1:]
        return list(self.get(f"platforms.{platform}.fallback_file_hosts", []) or [])

    def get_file_host_fallback_map(self) -> dict:
        return dict(self.get("platforms.pawchive.file_host_fallbacks", {}) or {})

    def get_img_host(self, platform: str = "pawchive") -> str:
        return self.get(f"platforms.{platform}.img_host", "img.pawchive.pw")

    def get_img_fallback_hosts(self, platform: str = "pawchive") -> list:
        return list(self.get(f"platforms.{platform}.img_fallback_hosts", ["img.kemono.su"]) or [])

    def get_thumbnail_prefix(self) -> str:
        return self.get("platforms.pawchive.thumbnail_path_prefix", "/thumbnail/data")

    def get_endpoint_url(self, domain: str, endpoint_key: str, **kwargs) -> str:
        template = self.get(f"api.endpoints.{endpoint_key}", "")
        path = template.format(**kwargs) if kwargs else template
        return f"https://{domain}{path}"

    def get_headers(self, profile: str = "browser", referer: str = None, accept: str = None) -> dict:
        ua_key_map = {
            "browser": "headers.browser_user_agent",
            "discord": "headers.discord_user_agent",
            "pawchive_client": "headers.pawchive_client_user_agent",
            "mega": "headers.mega_user_agent",
            "support": "headers.support_user_agent",
        }
        ua = self.get(ua_key_map.get(profile, "headers.browser_user_agent"))
        hdrs = {"User-Agent": ua}
        if accept:
            hdrs["Accept"] = accept
        if referer:
            hdrs["Referer"] = referer
        return hdrs

    def get_favorites_sources(self) -> list:
        sources = []
        for plat, label in (("kemono", "Kemono.cr"), ("coomer", "Coomer.st"), ("pawchive", "Pawchive")):
            dom = self.get_domain(plat, "primary_domain")
            fb = self.get_domain(plat, "fallback_domain")
            name = dom.capitalize() if plat != "pawchive" else "Pawchive"
            sources.append({
                "name": name or label,
                "domain": dom,
                "fallback": fb,
                "artists_url": self.get_endpoint_url(dom, "favorites_artists"),
                "posts_url": self.get_endpoint_url(dom, "favorites_posts"),
            })
        return sources

    def get_batch_handlers(self) -> dict:
        return self.get("batch_handlers", {}) or {}


remote_config = RemoteConfigManager()

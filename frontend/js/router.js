import { canAccess } from "./permissions.js";
import { readAccount, signOut } from "./auth.js";
<<<<<<< HEAD
import { renderCredentials, renderProfile, renderUserAdmin } from "./pages/auth.js";
import { initListTeachers } from "./pages/teachers/list_teachers.js";
import { initProfileTeacher } from "./pages/teachers/profile_teachers.js";
import { initAdminTeachers } from "./pages/teachers/admin_teachers.js";
import { initNewsPage } from "./pages/news.js";
import { initNewsDetailPage } from "./pages/news_detail.js";
=======
import { renderCredentials, renderProfile } from "./pages/auth.js";
import { initListTeachers } from "./pages/teachers/list_teachers.js";
import { initProfileTeacher } from "./pages/teachers/profile_teachers.js";
import { initNewsPage } from "./pages/news.js";
import { initNewsDetailPage } from "./pages/news_detail.js";
import { renderAdminPanel } from "./pages/admin.js";
>>>>>>> Info
import { initSchedulePage } from "./pages/schedule.js";
import { initScheduleEditPage } from "./pages/schedule-edit.js";


const routes = [
  { path: /^\/$/, template: "/pages/home.html" },
<<<<<<< HEAD
=======
  { path: /^\/about\/?$/, template: "/pages/about.html" },
>>>>>>> Info
  { path: /^\/teachers\/?$/, template: "/pages/teachers/teachers.html", init: initListTeachers },
  {
    path: /^\/teachers\/(\d+)\/?$/,
    template: "/pages/teachers/profile_teachers.html",
    init: (match) => initProfileTeacher({ id: match[1] }),
  },
  {
    path: /^\/news\/?$/,
    template: "/pages/news/news.html",
    init: (_, account) => initNewsPage(account?.role === "admin"),
  },
  {
    path: /^\/news\/(\d+)\/?$/,
    template: "/pages/news/news_detail.html",
    init: (match) => initNewsDetailPage(match[1]),
  },
  {
    path: /^\/teachers\/admin\/?$/,
<<<<<<< HEAD
    template: "/pages/teachers/admin_teachers.html",
    fragment: "#teachers-admin-template",
    access: "admin",
    init: initAdminTeachers,
  },
  { path: /^\/admin\/users\/?$/, access: "admin", init: () => renderUserAdmin(app) },
=======
    access: "admin",
    init: () => renderAdminPanel(app, "teachers"),
  },
  { path: /^\/admin(?:\/(users|roles|teachers))?\/?$/, access: "admin", init: (match) => renderAdminPanel(app, match[1] || "users") },
>>>>>>> Info
  { path: /^\/profile\/?$/, access: "account", init: (_, account) => renderProfile(app, account) },
  {
    path: /^\/(login)\/?$/,
    init: ([, mode], account) => {
      if (account) {
        navigate("/profile", { replace: true });
      } else {
        renderCredentials(app, navigate);
      }
    },
  },

  {
<<<<<<< HEAD
    re: /^\/schedule\/edit\/?$/,
    load: async () => {
      const res = await fetch("/pages/schedule/schedule-edit.html");
      app.innerHTML = await res.text();
      return await initScheduleEditPage();   
    },
  },

  {
     re: /^\/schedule\/?$/,
    load: async () => {
      const res = await fetch("/pages/schedule/schedule.html");
      app.innerHTML = await res.text();
      return await initSchedulePage();      
    },
=======
    path: /^\/schedule\/edit\/?$/, access: "admin",
    template: "/pages/schedule-edit.html", init: initScheduleEditPage,
  },

  {
    path: /^\/schedule\/?$/, access: "schedule",
    template: "/pages/schedule.html", init: (_, account) => initSchedulePage(account.role === "admin"),
>>>>>>> Info
  },
];

const app = document.getElementById("app");
const logoutButton = document.getElementById("sign-out");
const authStatus = document.getElementById("auth-status");
let renderVersion = 0;

function updateNavigation(account) {
  document.querySelectorAll("[data-auth]").forEach((element) => {
    const access = element.dataset.auth;
    element.hidden = !canAccess(account, access);
  });
}

function navigate(path, { replace = false, registered = false } = {}) {
  const update = replace ? "replaceState" : "pushState";
  history[update]({ registered }, "", path);
  render(location.pathname);
}

async function render(pathname) {
  const version = ++renderVersion;
  const route = routes.find(({ path }) => path.test(pathname));
  authStatus.textContent = "";
  app.textContent = "Загрузка...";

  try {
    const account = await readAccount().catch((error) => {
      if (route?.access) throw error;
      return null;
    });
    if (version !== renderVersion) return;
    updateNavigation(account);

    app.classList.toggle("home-view", pathname === "/");
    document.querySelectorAll("#site-nav a").forEach(a => {
<<<<<<< HEAD
      if (new URL(a.href).pathname === pathname) a.setAttribute("aria-current", "page");
=======
      if (new URL(a.href).pathname === pathname || (new URL(a.href).pathname === "/admin" && (pathname.startsWith("/admin/") || pathname === "/teachers/admin"))) a.setAttribute("aria-current", "page");
>>>>>>> Info
      else a.removeAttribute("aria-current");
    });
    if (!route) {
      app.textContent = "404";
      return;
    }
    if (route.access && !account) {
<<<<<<< HEAD
      navigate("/login", { replace: true });
=======
      navigate(`/login?next=${encodeURIComponent(pathname + location.search)}`, { replace: true });
>>>>>>> Info
      return;
    }
    if (!canAccess(account, route.access)) {
      app.textContent = "У вас нет прав для просмотра этого раздела.";
      return;
    }

    if (route.template) {
      const response = await fetch(route.template);
      if (!response.ok) throw new Error("Шаблон страницы недоступен");
      const html = await response.text();
      if (version !== renderVersion) return;
      if (route.fragment) {
        const document = new DOMParser().parseFromString(html, "text/html");
        app.replaceChildren(document.querySelector(route.fragment).content.cloneNode(true));
      } else {
        app.innerHTML = html;
      }
    }
    await route.init?.(pathname.match(route.path), account);
  } catch (error) {
    if (version === renderVersion) app.textContent = "Ошибка загрузки страницы.";
    console.error(error);
  }
}

logoutButton.addEventListener("click", async () => {
  logoutButton.disabled = true;
  try {
    await signOut();
    navigate("/", { replace: true });
  } catch (error) {
    authStatus.textContent = error.message;
  } finally {
    logoutButton.disabled = false;
  }
});

document.addEventListener("click", (event) => {
  const link = event.target.closest("a[data-link]");
  if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
<<<<<<< HEAD
=======
  if (app.querySelector(".schedule-edit-page")) return; // native navigation preserves beforeunload warning
>>>>>>> Info
  event.preventDefault();
  navigate(link.href);
});
window.addEventListener("popstate", () => render(location.pathname));
render(location.pathname);

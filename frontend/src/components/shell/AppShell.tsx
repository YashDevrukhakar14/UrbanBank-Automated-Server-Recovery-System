import { useEffect, useMemo, useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  Building2,
  ChevronsLeft,
  ChevronsRight,
  FlaskConical,
  LayoutGrid,
  LifeBuoy,
  LogOut,
  Monitor,
  Moon,
  Search,
  Server,
  Settings as SettingsIcon,
  Siren,
  Sun,
  Wrench,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { useOverview, useSettings } from "@/lib/queries";
import { useTheme } from "@/lib/theme";
import { cn, relativeTime } from "@/lib/format";
import { StatusDot } from "@/components/ui/badges";
import { Menu, MenuContent, MenuItem, MenuLabel, MenuSeparator, MenuTrigger, Popover, Tooltip } from "@/components/ui/overlay";
import { CommandPalette } from "./CommandPalette";

const NAV: { group: string; items: { to: string; label: string; icon: typeof Activity; end?: boolean }[] }[] = [
  {
    group: "Operate",
    items: [
      { to: "/", label: "Overview", icon: LayoutGrid, end: true },
      { to: "/infrastructure", label: "Infrastructure", icon: Server },
      { to: "/branches", label: "Branches", icon: Building2 },
      { to: "/incidents", label: "Incidents", icon: Siren },
      { to: "/alerts", label: "Alerts", icon: Bell },
      { to: "/recovery", label: "Recovery Operations", icon: Wrench },
      { to: "/simulation", label: "Failure Lab", icon: FlaskConical },
    ],
  },
  {
    group: "Analyse",
    items: [
      { to: "/analytics", label: "Reliability Analytics", icon: BarChart3 },
      { to: "/activity", label: "System Activity", icon: Activity },
    ],
  },
  { group: "Configure", items: [{ to: "/settings", label: "Settings", icon: SettingsIcon }] },
];

const COLLAPSE_KEY = "ub.sidebar.collapsed";
const SEEN_KEY = "ub.notifications.seen";

function readFlag(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function writeFlag(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* ignore */
  }
}

export function AppShell() {
  const [collapsed, setCollapsed] = useState(() => readFlag(COLLAPSE_KEY) === "1");
  const [paletteOpen, setPaletteOpen] = useState(false);
  const location = useLocation();

  useEffect(() => writeFlag(COLLAPSE_KEY, collapsed ? "1" : "0"), [collapsed]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="flex h-screen overflow-hidden bg-canvas">
      <aside
        className={cn(
          "hidden shrink-0 flex-col border-r border-line bg-surface transition-[width] duration-150 md:flex",
          collapsed ? "w-[56px]" : "w-[232px]",
        )}
      >
        <div className={cn("flex h-12 items-center border-b border-line", collapsed ? "justify-center" : "gap-2.5 px-4")}>
          <Logo />
          {!collapsed && (
            <div className="leading-tight">
              <div className="text-sm font-semibold tracking-tight">UrbanBank</div>
              <div className="text-2xs text-ink-3">Reliability Console</div>
            </div>
          )}
        </div>
        <nav className="scrollbar-thin flex-1 space-y-5 overflow-y-auto px-2 py-4" aria-label="Primary">
          {NAV.map((group) => (
            <div key={group.group} className="space-y-0.5">
              {!collapsed && <div className="label px-2 pb-1.5">{group.group}</div>}
              {group.items.map((item) => (
                <SideLink key={item.to} {...item} collapsed={collapsed} />
              ))}
            </div>
          ))}
        </nav>
        <button
          onClick={() => setCollapsed((c) => !c)}
          className="flex h-10 items-center gap-2 border-t border-line px-4 text-xs text-ink-3 hover:text-ink"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <ChevronsRight className="mx-auto h-4 w-4" /> : <><ChevronsLeft className="h-4 w-4" /> Collapse</>}
        </button>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar onSearch={() => setPaletteOpen(true)} />
        <main key={location.pathname} className="scrollbar-thin flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-[1400px] px-4 py-6 md:px-8 animate-fade-in">
            <Outlet />
          </div>
        </main>
      </div>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
    </div>
  );
}

function SideLink({ to, label, icon: Icon, end, collapsed }: { to: string; label: string; icon: typeof Activity; end?: boolean; collapsed: boolean }) {
  const link = (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        cn(
          "flex h-8 items-center gap-2.5 rounded px-2 text-sm transition-colors",
          collapsed && "justify-center",
          isActive ? "bg-accent-soft font-medium text-accent" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
        )
      }
    >
      <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} />
      {!collapsed && <span className="truncate">{label}</span>}
    </NavLink>
  );
  return collapsed ? <Tooltip content={label}>{link}</Tooltip> : link;
}

function Logo() {
  return (
    <svg viewBox="0 0 32 32" className="h-7 w-7 shrink-0" aria-hidden>
      <rect width="32" height="32" rx="7" className="fill-accent" />
      <path d="M9 8v9.5a7 7 0 0 0 14 0V8" fill="none" className="stroke-accent-fg" strokeWidth="3" strokeLinecap="round" />
      <circle cx="23" cy="8" r="2.4" className="fill-ok" />
    </svg>
  );
}

const OVERALL: Record<string, string> = { operational: "All systems operational", degraded: "Degraded performance", outage: "Active outage" };

function TopBar({ onSearch }: { onSearch: () => void }) {
  const { data: overview } = useOverview();
  const { data: settings } = useSettings();
  const env = settings?.environment;
  const status = overview?.overall_status ?? "unknown";
  const navigate = useNavigate();

  return (
    <header className="flex h-12 shrink-0 items-center gap-3 border-b border-line bg-surface px-4 md:px-6">
      <div className="flex items-center gap-2 md:hidden">
        <Logo />
      </div>
      <div className="flex min-w-0 items-center gap-3">
        {env && (
          <span className="hidden items-center gap-1.5 rounded border border-line bg-surface-2 px-2 py-0.5 font-mono text-2xs uppercase text-ink-2 sm:inline-flex">
            {String(env.app_env)} <span className="text-ink-3">·</span> simulated fleet
          </span>
        )}
        <button
          onClick={() => navigate(status === "operational" ? "/" : "/incidents?open_only=true")}
          className="flex min-w-0 items-center gap-2 text-sm"
        >
          <StatusDot status={status} />
          <span className="truncate text-ink-2">{OVERALL[status] ?? "Connecting…"}</span>
          {overview?.worker && overview.worker.status !== "running" && (
            <span className="hidden rounded bg-warn/10 px-1.5 text-2xs text-warn lg:inline">monitor {overview.worker.status}</span>
          )}
        </button>
      </div>

      <div className="ml-auto flex items-center gap-1.5">
        <button
          onClick={onSearch}
          className="hidden h-8 w-64 items-center gap-2 rounded border border-line bg-surface-2 px-2.5 text-sm text-ink-3 transition-colors hover:border-line-strong lg:flex"
        >
          <Search className="h-3.5 w-3.5" />
          Search branches, servers, incidents
          <kbd className="ml-auto rounded border border-line bg-surface px-1 font-mono text-2xs">⌘K</kbd>
        </button>
        <button onClick={onSearch} className="flex h-8 w-8 items-center justify-center rounded text-ink-2 hover:bg-surface-2 lg:hidden" aria-label="Search">
          <Search className="h-4 w-4" />
        </button>
        <Notifications />
        <UserMenu />
      </div>
    </header>
  );
}

function Notifications() {
  const { data } = useOverview();
  const navigate = useNavigate();
  const [seen, setSeen] = useState(() => Number(readFlag(SEEN_KEY) ?? 0));
  const events = useMemo(() => data?.events ?? [], [data]);
  const unread = events.filter((e) => new Date(e.created_at).getTime() > seen).length;

  const markSeen = () => {
    const now = Date.now();
    setSeen(now);
    writeFlag(SEEN_KEY, String(now));
  };

  return (
    <Popover
      trigger={
        <button
          className="relative flex h-8 w-8 items-center justify-center rounded text-ink-2 hover:bg-surface-2"
          aria-label={`Notifications${unread ? `, ${unread} unread` : ""}`}
          onClick={() => setTimeout(markSeen, 1500)}
        >
          <Bell className="h-4 w-4" />
          {unread > 0 && (
            <span className="absolute right-1 top-1 flex h-3.5 min-w-3.5 items-center justify-center rounded-full bg-crit px-1 text-[9px] font-semibold text-white">
              {unread > 9 ? "9+" : unread}
            </span>
          )}
        </button>
      }
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
        <span className="text-sm font-semibold">Operational events</span>
        <button className="text-xs text-ink-3 hover:text-ink" onClick={() => navigate("/activity")}>View audit trail</button>
      </div>
      <ul className="scrollbar-thin max-h-[360px] divide-y divide-line overflow-y-auto">
        {events.length === 0 && <li className="px-4 py-8 text-center text-sm text-ink-3">No incident activity yet</li>}
        {events.map((e) => (
          <li key={e.id}>
            <button className="w-full px-4 py-2.5 text-left hover:bg-surface-2" onClick={() => navigate(`/incidents/${e.reference}`)}>
              <div className="flex items-center gap-2 text-xs text-ink-3">
                <span className="font-mono">{e.reference}</span>
                <span>·</span>
                <span>{relativeTime(e.created_at)}</span>
                {new Date(e.created_at).getTime() > seen && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-accent" />}
              </div>
              <div className="mt-0.5 line-clamp-2 text-sm">{e.message}</div>
            </button>
          </li>
        ))}
      </ul>
    </Popover>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const navigate = useNavigate();
  if (!user) return null;
  const initials = user.full_name.split(" ").map((p) => p[0]).slice(0, 2).join("");
  const themeItem = (value: typeof theme, label: string, icon: ReactNode) => (
    <MenuItem onSelect={() => setTheme(value)}>
      {icon}
      {label}
      {theme === value && <span className="ml-auto text-accent">●</span>}
    </MenuItem>
  );
  return (
    <Menu>
      <MenuTrigger asChild>
        <button className="ml-1 flex h-8 items-center gap-2 rounded pl-1 pr-2 hover:bg-surface-2" aria-label="Account menu">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-accent text-[10px] font-semibold text-accent-fg">{initials}</span>
          <span className="hidden text-left leading-tight xl:block">
            <span className="block text-xs font-medium">{user.full_name}</span>
            <span className="block text-2xs text-ink-3">{user.role_label}</span>
          </span>
        </button>
      </MenuTrigger>
      <MenuContent>
        <MenuLabel>{user.email}</MenuLabel>
        <MenuItem onSelect={() => navigate("/settings")}>
          <SettingsIcon className="h-3.5 w-3.5" /> Settings
        </MenuItem>
        <MenuItem onSelect={() => window.open("/api/docs", "_blank", "noopener")}>
          <LifeBuoy className="h-3.5 w-3.5" /> API documentation
        </MenuItem>
        <MenuSeparator />
        <MenuLabel>Theme</MenuLabel>
        {themeItem("system", "System", <Monitor className="h-3.5 w-3.5" />)}
        {themeItem("light", "Light", <Sun className="h-3.5 w-3.5" />)}
        {themeItem("dark", "Dark", <Moon className="h-3.5 w-3.5" />)}
        <MenuSeparator />
        <MenuItem danger onSelect={() => logout().then(() => navigate("/login"))}>
          <LogOut className="h-3.5 w-3.5" /> Sign out
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}

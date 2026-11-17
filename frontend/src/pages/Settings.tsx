import { useState } from "react";
import { Plus } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, usePlatform, useSettings, useUsers } from "@/lib/queries";
import { useTheme, type ThemePreference } from "@/lib/theme";
import { relativeTime } from "@/lib/format";
import type { Role, RuntimeSetting } from "@/lib/types";
import { Tag } from "@/components/ui/badges";
import { Button, ButtonLink } from "@/components/ui/button";
import { Field, Input, Segmented, Select, Switch } from "@/components/ui/form";
import { Dialog } from "@/components/ui/overlay";
import { KeyValue, Mono, PageHeader, Section, SkeletonRows } from "@/components/ui/layout";
import { Table, Td, Th, THead, Tr } from "@/components/ui/table";

const ROLES: { value: Role; label: string }[] = [
  { value: "admin", label: "Administrator" },
  { value: "engineer", label: "Infrastructure Engineer" },
  { value: "responder", label: "Incident Responder" },
  { value: "observer", label: "Read-only Observer" },
];

export default function SettingsPage() {
  const { user, can } = useAuth();
  const { data } = useSettings();
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Settings" title="Configuration" description="Runtime controls are stored in the database and audited. Deployment configuration comes from environment variables and is read-only here." />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-6">
          <Section title="Monitoring & recovery controls" description={can("settings:manage") ? undefined : "Only administrators can change these."} flush>
            {!data ? <SkeletonRows rows={3} /> : (
              <ul className="divide-y divide-line">
                {data.runtime.map((s) => <RuntimeRow key={s.key} s={s} editable={can("settings:manage")} />)}
              </ul>
            )}
          </Section>
          <Section title="Alert thresholds" description="Thresholds, consecutive-sample windows and severities are managed per rule.">
            <ButtonLink to="/alerts?tab=rules" variant="outline" size="sm">Open alert rules</ButtonLink>
          </Section>
          {can("users:manage") && <Users currentUserId={user!.id} />}
        </div>
        <div className="space-y-6">
          <Preferences />
          <Section title="Environment" description="From deployment configuration">
            {data && <KeyValue items={Object.entries(data.environment).map(([k, v]) => [<Mono key={k}>{k}</Mono>, <Mono>{String(v)}</Mono>])} />}
          </Section>
          <Platform />
        </div>
      </div>
    </div>
  );
}

function RuntimeRow({ s, editable }: { s: RuntimeSetting; editable: boolean }) {
  const save = useAction((value: unknown) => api.put(`/settings/${s.key}`, { value }), { success: "Setting saved", invalidate: ["settings", "overview"] });
  return (
    <li className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <Mono className="text-sm font-medium">{s.key}</Mono>
        <p className="text-xs text-ink-3">{s.description}</p>
        {s.updated_at && <p className="text-2xs text-ink-3">changed {relativeTime(s.updated_at)}</p>}
      </div>
      {s.kind === "bool" ? (
        <Switch label={s.key} checked={Boolean(s.value)} disabled={!editable || save.isPending} onCheckedChange={(v) => save.mutate(v)} />
      ) : (
        <Select value={String(s.value)} disabled={!editable} onChange={(e) => save.mutate(e.target.value)} className="w-36" aria-label={s.key}>
          {s.choices.map((c) => <option key={c}>{c}</option>)}
        </Select>
      )}
    </li>
  );
}

function Preferences() {
  const { theme, setTheme } = useTheme();
  const { user } = useAuth();
  return (
    <Section title="Your preferences">
      <div className="space-y-4">
        <Field label="Theme">
          <Segmented<ThemePreference> ariaLabel="Theme" value={theme} onChange={setTheme}
            options={[{ value: "system", label: "System" }, { value: "light", label: "Light" }, { value: "dark", label: "Dark" }]} />
        </Field>
        {user && (
          <KeyValue items={[
            ["Signed in as", user.email],
            ["Role", user.role_label],
            ["Permissions", <span className="flex flex-wrap gap-1">{user.permissions.length ? user.permissions.map((p) => <Tag key={p}>{p}</Tag>) : "read-only"}</span>],
          ]} />
        )}
      </div>
    </Section>
  );
}

function Platform() {
  const { data } = usePlatform();
  if (!data) return null;
  const mb = (n: unknown) => `${(Number(n) / 1024 / 1024).toFixed(0)} MB`;
  return (
    <Section title="API process" description="Real measurements of the running API process (not simulated)">
      <KeyValue items={[
        ["Version", <Mono>{String(data.version)}</Mono>],
        ["Uptime", <Mono>{Math.round(Number(data.uptime_seconds))}s</Mono>],
        ["Process CPU", <Mono>{String(data.process_cpu_percent)}%</Mono>],
        ["Resident memory", <Mono>{mb(data.process_rss_bytes)}</Mono>],
        ["Database", <Mono>{String(data.database_dialect)}</Mono>],
        ["DB pool", <Mono>{JSON.stringify(data.db_pool)}</Mono>],
      ]} />
    </Section>
  );
}

function Users({ currentUserId }: { currentUserId: number }) {
  const { data } = useUsers(true);
  const [creating, setCreating] = useState(false);
  const update = useAction(({ id, body }: { id: number; body: Record<string, unknown> }) => api.patch(`/users/${id}`, body), {
    success: "User updated",
    invalidate: ["users", "directory"],
  });
  return (
    <Section title="Users & roles" flush actions={<Button size="sm" variant="outline" onClick={() => setCreating(true)}><Plus className="h-3.5 w-3.5" /> Add user</Button>}>
      {!data ? <SkeletonRows rows={4} /> : (
        <Table>
          <THead><tr><Th>User</Th><Th>Role</Th><Th>Last sign-in</Th><Th className="text-right">Active</Th></tr></THead>
          <tbody>
            {data.map((u) => (
              <Tr key={u.id}>
                <Td><div className="font-medium">{u.full_name}</div><Mono className="text-2xs text-ink-3">{u.email}</Mono></Td>
                <Td>
                  <Select value={u.role} disabled={u.id === currentUserId} className="w-52" aria-label={`Role for ${u.email}`}
                    onChange={(e) => update.mutate({ id: u.id, body: { role: e.target.value } })}>
                    {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
                  </Select>
                </Td>
                <Td className="text-xs text-ink-3">{relativeTime(u.last_login_at)}</Td>
                <Td className="text-right">
                  <Switch label={`Active ${u.email}`} checked={u.is_active} disabled={u.id === currentUserId}
                    onCheckedChange={(v) => update.mutate({ id: u.id, body: { is_active: v } })} />
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
      {creating && <CreateUser onClose={() => setCreating(false)} />}
    </Section>
  );
}

function CreateUser({ onClose }: { onClose: () => void }) {
  const [form, setForm] = useState({ email: "", full_name: "", role: "observer" as Role, password: "" });
  const create = useAction(() => api.post("/users", form), { success: "User created", invalidate: ["users", "directory"] });
  const valid = form.email.includes("@") && form.full_name.length >= 2 && form.password.length >= 12;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title="Add user" description="Passwords are hashed with bcrypt. Share the initial password through a secure channel."
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!valid} loading={create.isPending} onClick={() => create.mutate(undefined, { onSuccess: onClose })}>Create user</Button></>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Full name" htmlFor="fn"><Input id="fn" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
        <Field label="Email" htmlFor="em"><Input id="em" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
        <Field label="Role" htmlFor="rl">
          <Select id="rl" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
            {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
          </Select>
        </Field>
        <Field label="Initial password" htmlFor="pw" hint="Minimum 12 characters">
          <Input id="pw" type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </Field>
      </div>
    </Dialog>
  );
}


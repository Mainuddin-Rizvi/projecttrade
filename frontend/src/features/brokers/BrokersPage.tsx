import { useMemo, useState } from "react";
import { Plus, Link2, KeyRound, Trash2, RefreshCw } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import {
  useAccountMetrics, useFyersStatus, useFyersAccounts, useSymbolActions,
  useAccountActions, useStrategies,
} from "@/lib/queries";
import { api } from "@/lib/api";
import { formatINR, cn } from "@/lib/utils";

const blankAccount = () => ({
  username: "", mobile: "", email: "", broker: "fyers", strategy_id: "",
  client_id: "", api_secret: "", redirect_uri: "http://127.0.0.1:8000/api/fyers/callback",
});

export default function BrokersPage() {
  const { data: accounts = [] } = useAccountMetrics();
  const { data: fyers } = useFyersStatus();
  const { data: fyersAccounts = [] } = useFyersAccounts();
  const { data: strategies = [] } = useStrategies();
  const { reconnectFyers } = useSymbolActions();
  const actions = useAccountActions();

  const templates = useMemo(() => strategies.filter((s) => s.is_template), [strategies]);
  const fyersById = useMemo(
    () => Object.fromEntries(fyersAccounts.map((f) => [f.account_id, f])),
    [fyersAccounts]
  );

  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState(blankAccount);
  const [editCreds, setEditCreds] = useState<{ id: string; client_id: string; api_secret: string } | null>(null);

  const loginUrl = (accountId?: string) =>
    `${api.defaults.baseURL}/fyers/login${accountId ? `?account_id=${accountId}` : ""}`;

  const submitAdd = () => {
    if (form.username.length < 2 || form.mobile.length < 7 || form.email.length < 5 || !form.strategy_id) return;
    actions.create.mutate(form, { onSuccess: () => { setForm(blankAccount()); setShowAdd(false); } });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Brokers & Users"
        description="Connect multiple FYERS accounts (one per person) and assign strategies to each."
        actions={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => reconnectFyers.mutate()} disabled={reconnectFyers.isPending}>
              <RefreshCw className={`h-4 w-4 ${reconnectFyers.isPending ? "animate-spin" : ""}`} /> Reconnect feed
            </Button>
            <Button onClick={() => setShowAdd((v) => !v)}>
              <Plus className="h-4 w-4" /> {showAdd ? "Close" : "Add Account"}
            </Button>
          </div>
        }
      />

      {/* Add account inline form */}
      {showAdd && (
        <Card className="border-primary/40 ring-1 ring-primary/20">
          <CardHeader><CardTitle>Add a FYERS account</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <Field label="Person / name"><Input className="h-8" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} placeholder="e.g. Rahul" /></Field>
              <Field label="Mobile"><Input className="h-8" value={form.mobile} onChange={(e) => setForm({ ...form, mobile: e.target.value })} placeholder="9xxxxxxxxx" /></Field>
              <Field label="Email"><Input className="h-8" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="name@email.com" /></Field>
              <Field label="Broker">
                <Select value={form.broker} onValueChange={(v) => setForm({ ...form, broker: v })}>
                  <SelectTrigger className="h-8"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="fyers">FYERS</SelectItem>
                    <SelectItem value="shoonya">Shoonya</SelectItem>
                    <SelectItem value="paper">Paper</SelectItem>
                  </SelectContent>
                </Select>
              </Field>
              <Field label="Assign strategy (template)">
                <Select value={form.strategy_id} onValueChange={(v) => setForm({ ...form, strategy_id: v })}>
                  <SelectTrigger className="h-8"><SelectValue placeholder="Select template" /></SelectTrigger>
                  <SelectContent>{templates.map((t) => <SelectItem key={t.id} value={t.id}>{t.name}</SelectItem>)}</SelectContent>
                </Select>
              </Field>
            </div>
            <div className="grid grid-cols-1 gap-3 rounded-md border p-3 sm:grid-cols-3">
              <Field label="FYERS Client/App ID"><Input className="h-8" value={form.client_id} onChange={(e) => setForm({ ...form, client_id: e.target.value })} placeholder="XXXXXX-100" /></Field>
              <Field label="FYERS Secret Key"><Input className="h-8" type="password" value={form.api_secret} onChange={(e) => setForm({ ...form, api_secret: e.target.value })} /></Field>
              <Field label="Redirect URI"><Input className="h-8" value={form.redirect_uri} onChange={(e) => setForm({ ...form, redirect_uri: e.target.value })} /></Field>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setShowAdd(false)}>Cancel</Button>
              <Button onClick={submitAdd} disabled={actions.create.isPending}>Add account</Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Global FYERS session (default account from .env) */}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 py-4 text-sm">
          <span className="text-muted-foreground">Default FYERS (.env):</span>
          <Badge variant={fyers?.available ? "success" : "muted"}>{fyers?.available ? "Token present" : "Not logged in"}</Badge>
          <span className="text-muted-foreground">Live feed:</span>
          <Badge variant={fyers?.feed?.connected ? "success" : "muted"}>{fyers?.feed?.connected ? "Connected" : "Offline"}</Badge>
          <a className="text-xs text-primary underline" href={loginUrl()} target="_blank" rel="noreferrer">Login default →</a>
        </CardContent>
      </Card>

      {/* Accounts table */}
      <Card>
        <CardHeader><CardTitle>Accounts ({accounts.length})</CardTitle></CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Person</TableHead>
                <TableHead>Broker</TableHead>
                <TableHead>Strategies</TableHead>
                <TableHead>FYERS</TableHead>
                <TableHead className="text-right">Overall P&L</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {accounts.map((a) => {
                const f = fyersById[a.account_id];
                const isFyers = a.broker === "fyers";
                return (
                  <TableRow key={a.account_id}>
                    <TableCell>
                      <div className="font-medium">{a.username}</div>
                      <div className="text-xs text-muted-foreground">{a.email || a.mobile || a.account_id}</div>
                    </TableCell>
                    <TableCell><Badge variant="secondary">{a.broker}</Badge></TableCell>
                    <TableCell className="max-w-xs truncate text-xs text-muted-foreground">{a.strategies}</TableCell>
                    <TableCell>
                      {isFyers ? (
                        <div className="flex flex-col gap-1">
                          <Badge variant={f?.connected ? "success" : f?.credentials_configured ? "muted" : "destructive"}>
                            {f?.connected ? "Connected" : f?.credentials_configured ? "Not logged in" : "No credentials"}
                          </Badge>
                        </div>
                      ) : <span className="text-xs text-muted-foreground">—</span>}
                    </TableCell>
                    <TableCell className={cn("text-right tabular", a.overall_pnl > 0 ? "text-success" : a.overall_pnl < 0 ? "text-destructive" : "")}>
                      {formatINR(a.overall_pnl)}
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center justify-end gap-1">
                        {isFyers && (
                          <>
                            <Button size="sm" variant="outline" asChild title="Connect this account to FYERS">
                              <a href={loginUrl(a.account_id)} target="_blank" rel="noreferrer"><Link2 className="h-3.5 w-3.5" /> Connect</a>
                            </Button>
                            <Button size="icon" variant="ghost" className="h-8 w-8" title="Edit credentials"
                              onClick={() => setEditCreds({ id: a.account_id, client_id: "", api_secret: "" })}>
                              <KeyRound className="h-4 w-4" />
                            </Button>
                          </>
                        )}
                        <Button size="icon" variant="ghost" className="h-8 w-8" title="Remove account"
                          onClick={() => actions.remove.mutate(a.account_id)}>
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
              {accounts.length === 0 && (
                <TableRow><TableCell colSpan={6} className="py-8 text-center text-muted-foreground">No accounts yet — click “Add Account”.</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Inline credential editor */}
      {editCreds && (
        <Card className="border-primary/40 ring-1 ring-primary/20">
          <CardHeader><CardTitle>Update FYERS credentials</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Field label="FYERS Client/App ID"><Input className="h-8" value={editCreds.client_id} onChange={(e) => setEditCreds({ ...editCreds, client_id: e.target.value })} placeholder="XXXXXX-100" /></Field>
              <Field label="FYERS Secret Key"><Input className="h-8" type="password" value={editCreds.api_secret} onChange={(e) => setEditCreds({ ...editCreds, api_secret: e.target.value })} /></Field>
            </div>
            <p className="text-xs text-muted-foreground">After saving, click <b>Connect</b> on the account to re-authenticate.</p>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setEditCreds(null)}>Cancel</Button>
              <Button onClick={() => actions.updateCredentials.mutate(
                { id: editCreds.id, body: { client_id: editCreds.client_id, api_secret: editCreds.api_secret } },
                { onSuccess: () => setEditCreds(null) }
              )}>Save credentials</Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1">
      <Label className="text-[10px]">{label}</Label>
      {children}
    </div>
  );
}

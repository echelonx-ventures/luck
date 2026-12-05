'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import {
  Mail,
  CreditCard,
  Database,
  Settings,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Send,
  Save,
  ChevronRight,
  ChevronDown,
} from 'lucide-react';

/* ------------------------------------------------------------------ */
/*  Types                                                              */
/* ------------------------------------------------------------------ */

interface ProviderField {
  name: string;
  label: string;
  field_type: string;
  required: boolean;
  default: string | number | boolean | null;
  help_text: string;
  choices: string[];
  masked: boolean;
}

interface ProviderDefinition {
  key: string;
  name: string;
  category: string;
  icon: string;
  description: string;
  fields: ProviderField[];
}

interface ProviderConfigResponse {
  provider_key: string;
  provider_name: string;
  active: boolean;
  fields: Record<string, string>;
}

/* ------------------------------------------------------------------ */
/*  Category helpers                                                   */
/* ------------------------------------------------------------------ */

const categoryIcons: Record<string, typeof Mail> = {
  email: Mail,
  payments: CreditCard,
  database: Database,
  other: Settings,
};

const categoryLabels: Record<string, string> = {
  email: 'Email Providers',
  payments: 'Payment Providers',
  database: 'Database Providers',
  other: 'Other Providers',
};

/* ------------------------------------------------------------------ */
/*  Field component                                                    */
/* ------------------------------------------------------------------ */

function FieldInput({
  field,
  value,
  onChange,
}: {
  field: ProviderField;
  value: string;
  onChange: (name: string, value: string) => void;
}) {
  if (field.field_type === 'boolean' && field.choices.length === 0) {
    return (
      <div>
        <label className="block text-sm font-medium text-foreground mb-1">
          {field.label}
          {field.required && <span className="text-red-500 ml-1">*</span>}
        </label>
        <select
          value={value || 'false'}
          onChange={(e) => onChange(field.name, e.target.value)}
          className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
        >
          <option value="true">Yes</option>
          <option value="false">No</option>
        </select>
        {field.help_text && (
          <p className="mt-1 text-xs text-muted-foreground">{field.help_text}</p>
        )}
      </div>
    );
  }

  if (field.choices.length > 0) {
    return (
      <div>
        <label className="block text-sm font-medium text-foreground mb-1">
          {field.label}
          {field.required && <span className="text-red-500 ml-1">*</span>}
        </label>
        <select
          value={value || field.choices[0] || ''}
          onChange={(e) => onChange(field.name, e.target.value)}
          className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
        >
          {field.choices.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        {field.help_text && (
          <p className="mt-1 text-xs text-muted-foreground">{field.help_text}</p>
        )}
      </div>
    );
  }

  const inputType =
    field.field_type === 'password' || field.masked ? 'password' : 'text';

  return (
    <div>
      <label className="block text-sm font-medium text-foreground mb-1">
        {field.label}
        {field.required && <span className="text-red-500 ml-1">*</span>}
      </label>
      <input
        type={inputType}
        value={value || ''}
        onChange={(e) => onChange(field.name, e.target.value)}
        className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
        placeholder={field.help_text || ''}
      />
      {field.help_text && (
        <p className="mt-1 text-xs text-muted-foreground">{field.help_text}</p>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Provider card (list view)                                          */
/* ------------------------------------------------------------------ */

function ProviderCard({
  provider,
  config,
  onSelect,
}: {
  provider: ProviderDefinition;
  config: ProviderConfigResponse | null;
  onSelect: () => void;
}) {
  const Icon = categoryIcons[provider.category] || categoryIcons.other;
  const isActive = config?.active ?? false;

  return (
    <button
      onClick={onSelect}
      className={`w-full text-left rounded-lg border p-4 transition-all hover:shadow-md ${
        isActive
          ? 'border-primary bg-primary/5'
          : 'border-border hover:border-primary/50'
      }`}
    >
      <div className="flex items-center gap-3">
        <div
          className={`flex h-10 w-10 items-center justify-center rounded-lg ${
            isActive ? 'bg-primary text-primary-foreground' : 'bg-muted'
          }`}
        >
          <Icon className="h-5 w-5" />
        </div>
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <span className="font-medium text-foreground">{provider.name}</span>
            {isActive && (
              <span className="inline-flex items-center rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium text-green-700">
                Active
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs text-muted-foreground">
            {provider.description || `${provider.fields.length} settings`}
          </p>
        </div>
        <ChevronRight className="h-4 w-4 text-muted-foreground" />
      </div>
    </button>
  );
}

/* ------------------------------------------------------------------ */
/*  Provider form (edit view)                                          */
/* ------------------------------------------------------------------ */

function ProviderForm({
  provider,
  config,
  onSave,
  onTest,
  onBack,
  saving,
  testing,
  message,
}: {
  provider: ProviderDefinition;
  config: ProviderConfigResponse | null;
  onSave: () => void;
  onTest: () => void;
  onBack: () => void;
  saving: boolean;
  testing: boolean;
  message: { type: 'success' | 'error'; text: string } | null;
}) {
  const [fields, setFields] = useState<Record<string, string>>(
    config?.fields || {}
  );

  const onChange = (name: string, value: string) => {
    setFields((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    // Validate required fields
    for (const field of provider.fields) {
      if (field.required && !fields[field.name]) {
        alert(`"${field.label}" is required`);
        return;
      }
    }
    onSave();
  };

  return (
    <div>
      <div className="mb-6">
        <button
          onClick={onBack}
          type="button"
          className="mb-4 text-sm text-muted-foreground hover:text-foreground"
        >
          ← Back to providers
        </button>
        <h2 className="text-2xl font-bold text-foreground">{provider.name}</h2>
        {provider.description && (
          <p className="mt-1 text-sm text-muted-foreground">
            {provider.description}
          </p>
        )}
      </div>

      {message && (
        <div
          className={`mb-4 flex items-center gap-2 rounded-lg p-3 text-sm ${
            message.type === 'success'
              ? 'bg-green-50 text-green-700'
              : 'bg-red-50 text-red-700'
          }`}
        >
          {message.type === 'success' ? (
            <CheckCircle2 className="h-4 w-4" />
          ) : (
            <AlertCircle className="h-4 w-4" />
          )}
          {message.text}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {provider.fields.map((field) => (
            <FieldInput
              key={field.name}
              field={field}
              value={fields[field.name] || ''}
              onChange={onChange}
            />
          ))}
        </div>

        <div className="flex items-center gap-3 pt-4">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90 disabled:opacity-50"
          >
            {saving ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Save className="h-4 w-4" />
            )}
            {saving ? 'Saving...' : 'Save Configuration'}
          </button>

          <button
            type="button"
            onClick={onTest}
            disabled={testing}
            className="inline-flex items-center gap-2 rounded-md border border-input bg-background px-4 py-2 text-sm font-medium text-foreground hover:bg-accent disabled:opacity-50"
          >
            {testing ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Send className="h-4 w-4" />
            )}
            {testing ? 'Testing...' : 'Test Configuration'}
          </button>
        </div>
      </form>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main page                                                          */
/* ------------------------------------------------------------------ */

export default function ProvidersSettingsPage() {
  const [providers, setProviders] = useState<ProviderDefinition[]>([]);
  const [configs, setConfigs] = useState<Record<string, ProviderConfigResponse | null>>(
    {}
  );
  const [loading, setLoading] = useState(true);
  const [selectedProvider, setSelectedProvider] = useState<string | null>(null);
  const [expandedCategories, setExpandedCategories] = useState<Record<string, boolean>>({
    email: true,
    payments: true,
    database: true,
    other: true,
  });
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [message, setMessage] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const toggleCategory = (cat: string) => {
    setExpandedCategories((prev) => ({ ...prev, [cat]: !prev[cat] }));
  };

  // Fetch all providers and their configs
  useEffect(() => {
    async function fetchProviders() {
      try {
        const response = await api.get('/settings/providers');
        const data = response.data;
        setProviders(data.providers);

        // Fetch config for each provider
        const configsMap: Record<string, ProviderConfigResponse | null> = {};
        for (const p of data.providers) {
          try {
            const cfg = await api.get(`/settings/providers/${p.key}/config`);
            configsMap[p.key] = cfg.data;
          } catch {
            configsMap[p.key] = null;
          }
        }
        setConfigs(configsMap);
      } catch (err) {
        console.error('Failed to load providers:', err);
      } finally {
        setLoading(false);
      }
    }
    fetchProviders();
  }, []);

  // Save provider config
  const handleSave = async () => {
    if (!selectedProvider) return;
    setSaving(true);
    setMessage(null);

    const selected = providers.find((p) => p.key === selectedProvider);
    if (!selected) return;

    const fieldsToSave: Record<string, string> = {};
    for (const field of selected.fields) {
      const val = (configs[selectedProvider]?.fields?.[field.name] || '').trim();
      if (val) {
        fieldsToSave[field.name] = val;
      }
    }

    try {
      await api.put(`/settings/providers/${selectedProvider}/config`, {
        fields: fieldsToSave,
      });
      // Reload config
      const cfg = await api.get(`/settings/providers/${selectedProvider}/config`);
      setConfigs((prev) => ({ ...prev, [selectedProvider]: cfg.data }));
      setMessage({
        type: 'success',
        text: `${selected.name} configuration saved and activated.`,
      });
    } catch (err: any) {
      setMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to save configuration',
      });
    } finally {
      setSaving(false);
    }
  };

  // Test provider config
  const handleTest = async () => {
    if (!selectedProvider) return;
    setTesting(true);
    setMessage(null);

    try {
      const result = await api.post(`/settings/providers/${selectedProvider}/test`);
      setMessage({
        type: result.data.ok ? 'success' : 'error',
        text: result.data.message,
      });
    } catch (err: any) {
      setMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to test configuration',
      });
    } finally {
      setTesting(false);
    }
  };

  // Group providers by category
  const grouped = providers.reduce((acc, p) => {
    const cat = p.category || 'other';
    if (!acc[cat]) acc[cat] = [];
    acc[cat].push(p);
    return acc;
  }, {} as Record<string, ProviderDefinition[]>);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  const selectedDef = providers.find((p) => p.key === selectedProvider);

  // When selectedDef exists, selectedProvider is guaranteed to be a string
  const activeProviderKey = selectedDef ? selectedProvider! : null;

  return (
    <div className="max-w-4xl">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-foreground">Provider Settings</h1>
        <p className="mt-2 text-muted-foreground">
          Configure external services — email, payments, databases and more.
          Each category supports one active provider at a time.
        </p>
      </div>

      {selectedDef ? (
        <ProviderForm
          provider={selectedDef}
          config={configs[activeProviderKey!] || null}
          onSave={handleSave}
          onTest={handleTest}
          onBack={() => {
            setSelectedProvider(null);
            setMessage(null);
          }}
          saving={saving}
          testing={testing}
          message={message}
        />
      ) : (
        <div className="space-y-6">
          {Object.entries(grouped).map(([category, providersInCat]) => {
            const Icon = categoryIcons[category] || categoryIcons.other;
            const label = categoryLabels[category] || category;
            const isExpanded = expandedCategories[category] ?? true;

            return (
              <div key={category} className="rounded-lg border border-border">
                <button
                  onClick={() => toggleCategory(category)}
                  className="flex w-full items-center gap-3 px-4 py-3 text-left"
                >
                  <Icon className="h-5 w-5 text-muted-foreground" />
                  <span className="font-medium text-foreground">{label}</span>
                  <span className="ml-auto text-xs text-muted-foreground">
                    {providersInCat.length} provider
                    {providersInCat.length !== 1 ? 's' : ''}
                  </span>
                  {isExpanded ? (
                    <ChevronDown className="h-4 w-4 text-muted-foreground" />
                  ) : (
                    <ChevronRight className="h-4 w-4 text-muted-foreground" />
                  )}
                </button>

                {isExpanded && (
                  <div className="space-y-2 border-t border-border p-4">
                    {providersInCat.map((provider) => (
                      <ProviderCard
                        key={provider.key}
                        provider={provider}
                        config={configs[provider.key] || null}
                        onSelect={() => {
                          setSelectedProvider(provider.key);
                          setMessage(null);
                        }}
                      />
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

import { ChevronDown } from "lucide-react";
import { useId, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

import { cn } from "./cn";
import { CONTROL, CONTROL_BAD, CONTROL_OK } from "./TextField";

function FieldShell({ id, label, error, hint, children, className }: {
  id: string;
  label: string;
  error?: string;
  hint?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={className}>
      <label htmlFor={id} className="block text-sm font-medium text-ink">
        {label}
      </label>
      <div className="mt-1.5">{children}</div>
      {error ? (
        <p id={`${id}-msg`} className="mt-1.5 text-xs text-danger">
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-msg`} className="mt-1.5 text-xs text-ink-muted">
            {hint}
          </p>
        )
      )}
    </div>
  );
}

export interface Option<T extends string> {
  value: T;
  label: string;
}

type SelectFieldProps<T extends string> = Omit<SelectHTMLAttributes<HTMLSelectElement>, "onChange" | "value"> & {
  label: string;
  value: T;
  options: Option<T>[];
  onChange: (value: T) => void;
  error?: string;
  hint?: string;
  /** Hide the label visually (still read by screen readers), for compact filter bars. */
  srOnlyLabel?: boolean;
};

export function SelectField<T extends string>({ label, value, options, onChange, error, hint, srOnlyLabel, className, ...props }: SelectFieldProps<T>) {
  const id = useId();
  const select = (
    <div className="relative">
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value as T)}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? `${id}-msg` : undefined}
        className={cn(CONTROL, error ? CONTROL_BAD : CONTROL_OK, "appearance-none pr-9")}
        {...props}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      <ChevronDown aria-hidden className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-ink-muted" />
    </div>
  );
  if (srOnlyLabel) {
    return (
      <div className={className}>
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        {select}
      </div>
    );
  }
  return (
    <FieldShell id={id} label={label} error={error} hint={hint} className={className}>
      {select}
    </FieldShell>
  );
}

type TextAreaFieldProps = TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; error?: string; hint?: string };

export function TextAreaField({ label, error, hint, className, ...props }: TextAreaFieldProps) {
  const id = useId();
  return (
    <FieldShell id={id} label={label} error={error} hint={hint} className={className}>
      <textarea
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? `${id}-msg` : undefined}
        className={cn(CONTROL, error ? CONTROL_BAD : CONTROL_OK, "min-h-24 resize-y")}
        {...props}
      />
    </FieldShell>
  );
}

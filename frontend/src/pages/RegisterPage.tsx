import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";

import FormAlert from "../components/FormAlert";
import TextField from "../components/TextField";
import { Button } from "../components/ui";
import { useAuth } from "../hooks/useAuth";
import AuthLayout from "../layouts/AuthLayout";
import { toApiError } from "../services/api";

type Fields = "full_name" | "email" | "password";

/** Mirrors the backend rules so most mistakes are caught before a round trip. */
function validate(values: Record<Fields, string>): Partial<Record<Fields, string>> {
  const errors: Partial<Record<Fields, string>> = {};
  if (!values.full_name.trim()) errors.full_name = "Enter your name.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim())) errors.email = "Enter a valid email address.";
  const pw = values.password;
  if (pw.length < 8) errors.password = "Use at least 8 characters.";
  else if (!/[A-Za-z]/.test(pw) || !/\d/.test(pw)) errors.password = "Include at least one letter and one number.";
  else if (new TextEncoder().encode(pw).length > 72) errors.password = "Use at most 72 bytes.";
  return errors;
}

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [values, setValues] = useState<Record<Fields, string>>({ full_name: "", email: "", password: "" });
  const [errors, setErrors] = useState<Partial<Record<Fields, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const set = (field: Fields) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setValues((v) => ({ ...v, [field]: e.target.value }));
    if (errors[field]) setErrors((errs) => ({ ...errs, [field]: undefined }));
  };

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    const clientErrors = validate(values);
    setErrors(clientErrors);
    if (Object.keys(clientErrors).length) return;

    setSubmitting(true);
    try {
      await register({ ...values, email: values.email.trim() });
      navigate("/", { replace: true });
    } catch (err) {
      const apiError = toApiError(err);
      const fieldErrors = apiError.fieldErrors();
      if (Object.keys(fieldErrors).length) setErrors(fieldErrors);
      else if (apiError.status === 409) setErrors({ email: apiError.message });
      else setFormError(apiError.message);
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Create your account" subtitle="Start automating business tasks with approval built in.">
      {formError && <FormAlert>{formError}</FormAlert>}
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <TextField label="Full name" autoComplete="name" value={values.full_name} onChange={set("full_name")} error={errors.full_name} />
        <TextField label="Work email" type="email" autoComplete="email" value={values.email} onChange={set("email")} error={errors.email} />
        <TextField
          label="Password"
          type="password"
          autoComplete="new-password"
          value={values.password}
          onChange={set("password")}
          error={errors.password}
          hint="At least 8 characters, with a letter and a number."
        />
        <Button type="submit" variant="primary" className="w-full justify-center py-2" disabled={submitting}>
          {submitting ? "Creating account…" : "Create account"}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-ink-muted">
        Already have an account?{" "}
        <Link to="/login" className="font-medium text-brand-700 hover:underline">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}

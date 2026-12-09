import { useEffect, useState, type FormEvent } from "react";

import { dateInputToIso, isoToDateInput } from "../lib/format";
import { options, TASK_PRIORITY, TASK_STATUS } from "../lib/labels";
import { toApiError } from "../services/api";
import type { TaskInput } from "../services/tasks";
import type { Task, TaskPriority, TaskStatus } from "../types/api";
import { Dialog } from "./Dialog";
import { SelectField, TextAreaField } from "./fields";
import FormAlert from "./FormAlert";
import TextField from "./TextField";
import { Button } from "./ui";

interface Props {
  open: boolean;
  task: Task | null; // null = create
  onClose: () => void;
  onSubmit: (input: TaskInput) => Promise<void>;
}

interface FormState {
  title: string;
  description: string;
  priority: TaskPriority;
  status: TaskStatus;
  due: string;
}

const EMPTY: FormState = { title: "", description: "", priority: "medium", status: "todo", due: "" };

function fromTask(task: Task | null): FormState {
  if (!task) return EMPTY;
  return {
    title: task.title,
    description: task.description ?? "",
    priority: task.priority,
    status: task.status,
    due: isoToDateInput(task.due_at),
  };
}

export default function TaskFormDialog({ open, task, onClose, onSubmit }: Props) {
  const [form, setForm] = useState<FormState>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setForm(fromTask(task));
      setErrors({});
      setFormError(null);
      setSaving(false);
    }
  }, [open, task]);

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm((f) => ({ ...f, [key]: value }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!form.title.trim()) {
      setErrors({ title: "Give the task a title." });
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await onSubmit({
        title: form.title,
        description: form.description.trim() || null,
        priority: form.priority,
        status: form.status,
        due_at: dateInputToIso(form.due),
      });
    } catch (err) {
      const apiError = toApiError(err);
      const fields = apiError.fieldErrors();
      if (Object.keys(fields).length) setErrors(fields);
      else setFormError(apiError.message);
      setSaving(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={task ? "Edit task" : "New task"}
      footer={
        <>
          <Button onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="task-form" variant="primary" disabled={saving}>
            {saving ? "Saving…" : task ? "Save changes" : "Create task"}
          </Button>
        </>
      }
    >
      {formError && <FormAlert>{formError}</FormAlert>}
      <form id="task-form" onSubmit={submit} className="space-y-4" noValidate>
        <TextField label="Title" value={form.title} onChange={(e) => set("title", e.target.value)} error={errors.title} maxLength={200} autoFocus />
        <TextAreaField
          label="Description"
          value={form.description}
          onChange={(e) => set("description", e.target.value)}
          error={errors.description}
          maxLength={5000}
          rows={3}
        />
        <div className="grid gap-4 sm:grid-cols-3">
          <SelectField label="Priority" value={form.priority} options={options(TASK_PRIORITY)} onChange={(v) => set("priority", v)} />
          <SelectField label="Status" value={form.status} options={options(TASK_STATUS)} onChange={(v) => set("status", v)} />
          <TextField label="Due date" type="date" value={form.due} onChange={(e) => set("due", e.target.value)} error={errors.due_at} />
        </div>
      </form>
    </Dialog>
  );
}

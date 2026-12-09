import { Link } from "react-router";

import { Card, PageHeader } from "../components/ui";

export default function NotFoundPage() {
  return (
    <>
      <PageHeader title="Page not found" />
      <Card className="px-6 py-14 text-center">
        <p className="text-sm text-ink-muted">That address does not match any page.</p>
        <Link to="/" className="btn-primary mt-5 inline-flex rounded-xl px-5 py-2.5 text-sm font-semibold">
          Back to the dashboard
        </Link>
      </Card>
    </>
  );
}

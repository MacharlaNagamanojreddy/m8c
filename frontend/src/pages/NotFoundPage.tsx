import { Link } from "react-router";

import { Card, PageHeader } from "../components/ui";

export default function NotFoundPage() {
  return (
    <>
      <PageHeader title="Page not found" />
      <Card className="px-6 py-10 text-center">
        <p className="text-sm text-ink-muted">That address does not match any page.</p>
        <Link to="/" className="mt-3 inline-block text-sm font-medium text-brand-700 hover:underline">
          Back to the dashboard
        </Link>
      </Card>
    </>
  );
}

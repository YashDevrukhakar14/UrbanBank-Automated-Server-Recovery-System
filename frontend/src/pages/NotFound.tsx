import { ButtonLink } from "@/components/ui/button";

export default function NotFoundPage() {
  return (
    <div className="flex flex-col items-start gap-3 py-20">
      <div className="label">404</div>
      <h1 className="text-xl font-semibold">This page does not exist</h1>
      <p className="text-sm text-ink-2">The link may be outdated, or the resource was removed.</p>
      <ButtonLink to="/" variant="outline">Back to overview</ButtonLink>
    </div>
  );
}

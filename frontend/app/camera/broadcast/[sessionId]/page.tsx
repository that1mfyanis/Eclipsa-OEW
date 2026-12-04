import { Suspense } from "react";
import { MobileCameraBroadcaster } from "@/components/camera/MobileCameraBroadcaster";

async function BroadcastContent({ params }: { params: Promise<{ sessionId: string }> }) {
  const { sessionId } = await params;
  return <MobileCameraBroadcaster sessionId={sessionId} />;
}

export default function BroadcastPage({ params }: { params: Promise<{ sessionId: string }> }) {
  return <Suspense fallback={<main className="min-h-dvh bg-[#030711]" />}><BroadcastContent params={params} /></Suspense>;
}

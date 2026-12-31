import { createSupabaseServerClient } from "@/lib/supabase-server";
import { NextRequest, NextResponse } from "next/server";

// Use private API_URL server-side if set, fall back to the public one
const API_URL = process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function handler(req: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const supabase = await createSupabaseServerClient();
  const { data: { user } } = await supabase.auth.getUser();

  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { path } = await params;
  const search = req.nextUrl.search;
  const url = `${API_URL}/${path.join("/")}${search}`;

  const body = req.method !== "GET" ? await req.arrayBuffer() : undefined;

  const res = await fetch(url, {
    method: req.method,
    headers: {
      "Content-Type": req.headers.get("Content-Type") || "application/json",
      "X-User-Id": user.id,
    },
    body: body ? Buffer.from(body) : undefined,
  });

  const contentType = res.headers.get("content-type") || "";

  // Binary responses (PDF, tex) — stream directly
  if (contentType.includes("application/pdf") || contentType.includes("application/x-tex")) {
    const blob = await res.arrayBuffer();
    return new NextResponse(blob, {
      status: res.status,
      headers: {
        "Content-Type": contentType,
        "Content-Disposition": res.headers.get("content-disposition") || "",
      },
    });
  }

  // Guard against non-JSON error responses from the backend
  if (!contentType.includes("application/json")) {
    const text = await res.text();
    return NextResponse.json(
      { error: text || "Backend returned a non-JSON response" },
      { status: res.status }
    );
  }

  const data = await res.json();
  return NextResponse.json(data, { status: res.status });
}

export { handler as GET, handler as POST };

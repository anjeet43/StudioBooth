import { createClient } from "npm:@supabase/supabase-js@2";

Deno.serve(async () => {
  const client = createClient(
    Deno.env.get("SUPABASE_URL")!,
    Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,
    { auth: { persistSession: false } },
  );
  const bucket = Deno.env.get("BOOTH_BUCKET") || "booth-photos";
  const { data: expired, error } = await client.from("booth_download_expirations")
    .select("object_path").lte("expires_at", new Date().toISOString()).limit(100);
  if (error) return new Response("Cleanup unavailable", { status: 503 });
  let removed = 0;
  for (const row of expired ?? []) {
    const { error: removeError } = await client.storage.from(bucket).remove([row.object_path]);
    if (removeError) continue;
    const { error: deleteError } = await client.from("booth_download_expirations")
      .delete().eq("object_path", row.object_path);
    if (!deleteError) removed++;
  }
  return Response.json({ removed });
});

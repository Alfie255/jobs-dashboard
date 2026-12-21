import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";

import { fetchJobs, fetchProfile, runSearch, saveProfile, sendResume } from "@/api/dashboard";
import type { JobResponse } from "@/api/generated/types.gen";
import { useAppName } from "@/app-name";

type ProfileForm = {
  target_roles: string;
  work_mode: string;
  location: string;
  resume_text: string;
  resume_filename: string | null;
};

const emptyForm: ProfileForm = {
  target_roles: "Remote product and technology roles",
  work_mode: "remote",
  location: "",
  resume_text: "",
  resume_filename: null,
};

const sourceOptions = [
  { id: "linkedin", label: "LinkedIn" },
  { id: "indeed", label: "Indeed" },
  { id: "fursa", label: "Fursa" },
] as const;

const JobCard = ({ job }: { job: JobResponse }) => {
  const missing = job.missing_information ?? [];
  return (
    <article className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold text-slate-900">{job.title}</h3>
          <p className="text-sm text-slate-600">
            {job.company || "Company not listed"}
            {job.location ? ` · ${job.location}` : ""}
          </p>
        </div>
        <span className="rounded-full bg-emerald-100 px-3 py-1 text-sm font-medium text-emerald-800">
          {job.score}% match
        </span>
      </div>
      <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-600">
        <span className="rounded bg-slate-100 px-2 py-1">{job.source}</span>
        <span className="rounded bg-slate-100 px-2 py-1">{job.work_mode.replace("_", " ")}</span>
      </div>
      {job.reason ? <p className="mt-3 text-sm text-slate-700">{job.reason}</p> : null}
      <a
        href={job.url}
        target="_blank"
        rel="noreferrer"
        className="mt-4 inline-block rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700"
      >
        View and apply
      </a>
      {job.cover_note || job.application_summary || missing.length > 0 ? (
        <details className="mt-4 rounded-md bg-slate-50 p-3 text-sm">
          <summary className="cursor-pointer font-medium text-slate-800">Application draft</summary>
          {job.cover_note ? (
            <div className="mt-3">
              <h4 className="font-medium text-slate-800">Cover note</h4>
              <p className="mt-1 whitespace-pre-wrap text-slate-700">{job.cover_note}</p>
            </div>
          ) : null}
          {job.application_summary ? (
            <div className="mt-3">
              <h4 className="font-medium text-slate-800">Why this fits</h4>
              <p className="mt-1 whitespace-pre-wrap text-slate-700">{job.application_summary}</p>
            </div>
          ) : null}
          {missing.length > 0 ? (
            <div className="mt-3">
              <h4 className="font-medium text-slate-800">Missing information</h4>
              <ul className="mt-1 list-disc pl-5 text-slate-700">
                {missing.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </details>
      ) : null}
    </article>
  );
};

export const Dashboard = () => {
  const appName = useAppName();
  const queryClient = useQueryClient();
  const [form, setForm] = useState<ProfileForm>(emptyForm);
  const [keywords, setKeywords] = useState("product");
  const [location, setLocation] = useState("remote");
  const [sources, setSources] = useState<Record<string, boolean>>({
    linkedin: true,
    indeed: true,
    fursa: true,
  });
  const [searchErrors, setSearchErrors] = useState<string[]>([]);
  const [notice, setNotice] = useState("");

  const profileQuery = useQuery({
    queryKey: ["profile"],
    queryFn: fetchProfile,
    enabled: typeof window !== "undefined",
  });
  const jobsQuery = useQuery({
    queryKey: ["jobs"],
    queryFn: fetchJobs,
    enabled: typeof window !== "undefined",
  });

  useEffect(() => {
    const profile = profileQuery.data;
    if (!profile) return;
    setForm({
      target_roles: profile.target_roles,
      work_mode: profile.work_mode,
      location: profile.location,
      resume_text: profile.resume_text,
      resume_filename: profile.resume_filename,
    });
  }, [profileQuery.data]);

  const profileMutation = useMutation({
    mutationFn: saveProfile,
    onSuccess: (profile) => {
      queryClient.setQueryData(["profile"], profile);
      setNotice("Profile saved.");
    },
    onError: (error: Error) => setNotice(error.message),
  });
  const resumeMutation = useMutation({
    mutationFn: sendResume,
    onSuccess: (profile) => {
      queryClient.setQueryData(["profile"], profile);
      setForm({
        target_roles: profile.target_roles,
        work_mode: profile.work_mode,
        location: profile.location,
        resume_text: profile.resume_text,
        resume_filename: profile.resume_filename,
      });
      setNotice("Resume uploaded and read.");
    },
    onError: (error: Error) => setNotice(error.message),
  });
  const searchMutation = useMutation({
    mutationFn: runSearch,
    onSuccess: async (response) => {
      const errors = Array.isArray(response.result.errors)
        ? response.result.errors.map((error) => String(error))
        : [];
      setSearchErrors(errors);
      setNotice(`Search ${response.execution_id} completed.`);
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (error: Error) => {
      setSearchErrors([error.message]);
      setNotice("");
    },
  });

  const updateField = (field: keyof ProfileForm, value: string) => {
    setForm((current) => ({ ...current, [field]: value }));
  };
  const submitProfile = (event: FormEvent) => {
    event.preventDefault();
    profileMutation.mutate({
      target_roles: form.target_roles,
      work_mode: form.work_mode,
      location: form.location,
      resume_text: form.resume_text,
      resume_filename: form.resume_filename,
    });
  };
  const submitSearch = (event: FormEvent) => {
    event.preventDefault();
    setSearchErrors([]);
    searchMutation.mutate({
      keywords,
      location,
      sources: sourceOptions.filter((source) => sources[source.id]).map((source) => source.id),
    });
  };
  const chooseResume = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) resumeMutation.mutate(file);
  };
  const selectedSources = sourceOptions.filter((source) => sources[source.id]);

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-8 p-6 md:p-10">
      <header>
        <p className="text-sm font-medium text-emerald-700">Job discovery, with you in control</p>
        <h1 className="mt-1 text-3xl font-bold text-slate-950">{appName}</h1>
        <p className="mt-2 max-w-3xl text-slate-600">
          Find remote product and technology opportunities, review resume-grounded drafts, and apply yourself.
          This dashboard never submits an application.
        </p>
      </header>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-900">Profile and resume</h2>
        {profileQuery.isLoading ? <p className="mt-3 text-sm text-slate-600">Loading profile…</p> : null}
        {profileQuery.error ? (
          <p role="alert" className="mt-3 text-sm text-red-700">
            {profileQuery.error.message}
          </p>
        ) : null}
        <form onSubmit={submitProfile} className="mt-4 grid gap-4 md:grid-cols-2">
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
            Target roles
            <input
              value={form.target_roles}
              onChange={(event) => updateField("target_roles", event.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2"
              required
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
            Work mode
            <select
              value={form.work_mode}
              onChange={(event) => updateField("work_mode", event.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2"
            >
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="on_site">On-site</option>
              <option value="anywhere">Anywhere</option>
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700 md:col-span-2">
            Location preference
            <input
              value={form.location}
              onChange={(event) => updateField("location", event.target.value)}
              placeholder="Remote, Tanzania, or leave blank"
              className="rounded-md border border-slate-300 px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700 md:col-span-2">
            Resume file (PDF, TXT, or MD)
            <input
              type="file"
              accept=".pdf,.txt,.md,application/pdf,text/plain,text/markdown"
              onChange={chooseResume}
              className="rounded-md border border-slate-300 px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700 md:col-span-2">
            Resume text
            <textarea
              value={form.resume_text}
              onChange={(event) => updateField("resume_text", event.target.value)}
              rows={6}
              className="rounded-md border border-slate-300 px-3 py-2"
            />
          </label>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={profileMutation.isPending}
              className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50"
            >
              {profileMutation.isPending ? "Saving…" : "Save profile"}
            </button>
            {resumeMutation.isPending ? <span className="ml-3 text-sm text-slate-600">Reading resume…</span> : null}
          </div>
        </form>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-900">Find jobs</h2>
        <form onSubmit={submitSearch} className="mt-4 grid gap-4 md:grid-cols-2">
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
            Keywords
            <input
              value={keywords}
              onChange={(event) => setKeywords(event.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
            Location
            <input
              value={location}
              onChange={(event) => setLocation(event.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2"
            />
          </label>
          <fieldset className="md:col-span-2">
            <legend className="text-sm font-medium text-slate-700">Sources</legend>
            <div className="mt-2 flex flex-wrap gap-4">
              {sourceOptions.map((source) => (
                <label key={source.id} className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={sources[source.id]}
                    onChange={(event) =>
                      setSources((current) => ({ ...current, [source.id]: event.target.checked }))
                    }
                  />
                  {source.label}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={searchMutation.isPending || selectedSources.length === 0}
              className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-600 disabled:opacity-50"
            >
              {searchMutation.isPending ? "Searching and drafting…" : "Search jobs"}
            </button>
          </div>
        </form>
        {searchErrors.length > 0 ? (
          <ul role="alert" className="mt-4 list-disc pl-5 text-sm text-red-700">
            {searchErrors.map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        ) : null}
        {notice ? <p className="mt-3 text-sm text-slate-600">{notice}</p> : null}
      </section>

      <section>
        <h2 className="text-xl font-semibold text-slate-900">Ranked opportunities</h2>
        {jobsQuery.isLoading ? <p className="mt-3 text-sm text-slate-600">Loading jobs…</p> : null}
        {jobsQuery.error ? (
          <p role="alert" className="mt-3 text-sm text-red-700">
            {jobsQuery.error.message}
          </p>
        ) : null}
        {jobsQuery.data?.length === 0 ? (
          <p className="mt-3 text-sm text-slate-600">No jobs stored yet. Run a search to get started.</p>
        ) : null}
        <div className="mt-4 grid gap-4">
          {jobsQuery.data?.map((job) => <JobCard key={job.job_id} job={job} />)}
        </div>
      </section>
    </main>
  );
};

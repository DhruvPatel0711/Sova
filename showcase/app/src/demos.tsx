// Raw demos: library defaults only. Props here carry content or make a demo run, never restyle it.
import { useState, type ReactNode } from "react";
import { FileText, Folder as FolderIcon, Home, Image, Inbox, Keyboard as KeyIcon, Mic, Settings, TriangleAlert, X } from "lucide-react";
import { toast } from "sonner";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import * as AD from "@/components/ui/alert-dialog";
import * as At from "@/components/ui/attachment";
import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Button } from "@/components/ui/button";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import * as Cmd from "@/components/ui/command";
import * as Dl from "@/components/ui/dialog";
import * as DM from "@/components/ui/dropdown-menu";
import * as Em from "@/components/ui/empty";
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { HoverCard, HoverCardContent, HoverCardTrigger } from "@/components/ui/hover-card";
import { Input } from "@/components/ui/input";
import * as It from "@/components/ui/item";
import { Kbd, KbdGroup } from "@/components/ui/kbd";
import { Message, MessageContent } from "@/components/ui/message";
import { Progress } from "@/components/ui/progress";
import * as Q from "@/components/ui/questionnaire";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import * as Sb from "@/components/ui/sidebar";
import { Toaster } from "@/components/ui/sonner";
import { Switch } from "@/components/ui/switch";
import * as Tb from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import * as Tr from "@/components/ui/trace";

import * as AModal from "@/aceternity/animated-modal";
import { Compare } from "@/aceternity/compare";
import { FloatingDock } from "@/aceternity/floating-dock";
import { Input as AInput } from "@/aceternity/input";
import { Keyboard } from "@/aceternity/keyboard";
import { Label as ALabel } from "@/aceternity/label";
import { Lens } from "@/aceternity/lens";
import { LinkPreview } from "@/aceternity/link-preview";
import { LiquidGlass } from "@/aceternity/liquid-glass";
import { LoaderFive, LoaderFour, LoaderOne, LoaderThree, LoaderTwo } from "@/aceternity/loader";
import { MultiStepLoader } from "@/aceternity/multi-step-loader";
import { Notch } from "@/aceternity/notch";
import { PlaceholdersAndVanishInput } from "@/aceternity/placeholders-and-vanish-input";
import { Button as StatefulButton } from "@/aceternity/stateful-button";
import { StickyBanner } from "@/aceternity/sticky-banner";
import { Tabs as ATabs } from "@/aceternity/tabs";
import { TextGenerateEffect } from "@/aceternity/text-generate-effect";
import { Timeline } from "@/aceternity/timeline";

import AgentGate from "@/bits/AgentGate";
import AnimatedList from "@/bits/AnimatedList";
import BlurText from "@/bits/BlurText";
import BranchedMenu from "@/bits/BranchedMenu";
import Dock from "@/bits/Dock";
import ElasticSlider from "@/bits/ElasticSlider";
import FocusLens from "@/bits/FocusLens";
import Folder from "@/bits/Folder";
import FuseButton from "@/bits/FuseButton";
import GhostComplete from "@/bits/GhostComplete";
import GlassSurface from "@/bits/GlassSurface";
import GlideSelect from "@/bits/GlideSelect";
import HoldButton from "@/bits/HoldButton";
import JellyRadio from "@/bits/JellyRadio";
import LatticeLoader from "@/bits/LatticeLoader";
import PromptBar from "@/bits/PromptBar";
import RewriteDiff from "@/bits/RewriteDiff";
import ScrubField from "@/bits/ScrubField";
import SignalOrb from "@/bits/SignalOrb";
import SlideCommit from "@/bits/SlideCommit";
import SourceStack from "@/bits/SourceStack";
import SpringCheck from "@/bits/SpringCheck";
import SquishSwitch from "@/bits/SquishSwitch";
import StatusMark from "@/bits/StatusMark";
import Stepper, { Step } from "@/bits/Stepper";
import SwipeRow from "@/bits/SwipeRow";
import SwipeToast from "@/bits/SwipeToast";
import ThoughtLine from "@/bits/ThoughtLine";
import VoicePill from "@/bits/VoicePill";

const picture = (sky: string, hill: string, sun: string) =>
  `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" width="800" height="500"><rect width="800" height="500" fill="${sky}"/><circle cx="590" cy="130" r="52" fill="${sun}"/><path d="M0 330 170 170l130 120L450 120l350 260v120H0z" fill="${hill}"/><path d="M0 420q220-80 420-20t380-30v130H0z" fill="#33414a"/><g fill="#fff" font-family="Segoe UI" font-size="13"><text x="60" y="470">Invoice 1041</text><text x="600" y="470">1,284.50</text></g></svg>`)}`;
const DAY = picture("#a9c3cf", "#5f7f8e", "#fbf3d9");
const NIGHT = picture("#1b2733", "#2c3f4c", "#e9e4d0");
const STEPS = ["Opened Downloads", "Grouping files by type", "Waiting for your approval"];
const I = 18;

function Toggle({ children }: { children: (on: boolean, set: (v: boolean) => void) => ReactNode }) {
  const [on, set] = useState(false);
  return children(on, set);
}
function StatusDemo() {
  const all = ["pending", "running", "done", "failed", "cancelled"] as const;
  const [s, set] = useState(1);
  return <div className="grid justify-items-center gap-4"><StatusMark status={all[s]} label="Rename 240 photos" /><Button variant="outline" size="sm" onClick={() => set((s + 1) % all.length)}>Next status</Button></div>;
}
function OrbDemo() {
  const all = ["idle", "listening", "thinking", "speaking"] as const;
  const [s, set] = useState(1);
  return <div className="grid justify-items-center gap-3"><SignalOrb state={all[s]} size={150} /><Button variant="outline" size="sm" onClick={() => set((s + 1) % all.length)}>{all[s]}, next</Button></div>;
}
function ProgressDemo() {
  const [v, set] = useState(26);
  return <div className="grid w-full gap-4"><Progress value={v} /><Button variant="outline" size="sm" onClick={() => set(v >= 100 ? 8 : Math.min(100, v + 23))}>Move forward</Button></div>;
}
function LatticeDemo() {
  const [s, set] = useState<"working" | "done">("working");
  return <div className="grid justify-items-center gap-4"><LatticeLoader label="Reading files" doneLabel="All files read" status={s} /><Button variant="outline" size="sm" onClick={() => set(s === "working" ? "done" : "working")}>Finish or restart</Button></div>;
}

export type Cell = { name: string; file: string; box?: boolean; tall?: boolean; warn?: string; night?: boolean; render: () => ReactNode };
export type Slot = { id: string; name: string; use: string; shadcn: Cell[]; aceternity: Cell[]; bits: Cell[]; paid?: string };
const c = (name: string, file: string, render: () => ReactNode, more: Partial<Cell> = {}): Cell => ({ name, file, render, ...more });

export const SLOTS: Slot[] = [
  { id: "panel", name: "Panel", use: "The surface everything sits on",
    shadcn: [c("Dialog", "dialog", () => <Dl.Dialog><Dl.DialogTrigger asChild><Button variant="outline">Open dialog</Button></Dl.DialogTrigger><Dl.DialogContent><Dl.DialogHeader><Dl.DialogTitle>Rename 240 photos</Dl.DialogTitle><Dl.DialogDescription>Nothing has changed yet.</Dl.DialogDescription></Dl.DialogHeader><Dl.DialogFooter><Button>Rename</Button></Dl.DialogFooter></Dl.DialogContent></Dl.Dialog>)],
    aceternity: [
      c("Animated Modal", "animated-modal", () => <AModal.Modal><AModal.ModalTrigger className="bg-black text-white dark:bg-white dark:text-black">Open modal</AModal.ModalTrigger><AModal.ModalBody><AModal.ModalContent><h4 className="text-lg font-semibold">Rename 240 photos</h4><p>Nothing has changed yet.</p></AModal.ModalContent><AModal.ModalFooter><Button>Rename</Button></AModal.ModalFooter></AModal.ModalBody></AModal.Modal>),
      c("Liquid Glass", "liquid-glass", () => <div className="grid h-56 w-full place-items-center rounded-xl bg-cover" style={{ backgroundImage: `url("${DAY}")` }}><LiquidGlass><div className="p-8 text-lg font-medium text-white">Rename 240 photos</div></LiquidGlass></div>)],
    bits: [c("Glass Surface", "GlassSurface", () => <div className="grid h-56 w-full place-items-center rounded-xl bg-cover" style={{ backgroundImage: `url("${DAY}")` }}><GlassSurface width={240} height={110}><span className="text-lg font-medium">Rename 240 photos</span></GlassSurface></div>)] },
  { id: "text", name: "Text answer", use: "An answer or explanation",
    shadcn: [c("Message + Bubble", "message, bubble", () => <div className="grid w-full gap-3"><Message align="end"><MessageContent><Bubble align="end"><BubbleContent>How big is my Downloads folder?</BubbleContent></Bubble></MessageContent></Message><Message><MessageContent><Bubble variant="secondary"><BubbleContent>It uses 18.4 GB. Three files make up most of it.</BubbleContent></Bubble></MessageContent></Message></div>)],
    aceternity: [c("Text Generate Effect", "text-generate-effect", () => <TextGenerateEffect words="Downloads uses 18.4 GB. Three files make up most of it." />)],
    bits: [c("Blur Text", "BlurText", () => <BlurText text="Downloads uses 18.4 GB. Three files make up most of it." className="text-xl" />)] },
  { id: "listening", name: "Listening", use: "Voice input while you hold the shortcut", paid: "Voice Orb", shadcn: [], aceternity: [],
    bits: [c("Voice Pill", "VoicePill", () => <VoicePill reactive="simulated" />, { night: true }), c("Signal Orb", "SignalOrb", () => <OrbDemo />)] },
  { id: "steps", name: "Steps", use: "What is done, happening and next",
    shadcn: [c("Trace", "trace", () => <Tr.Trace><Tr.TraceLine><Tr.TraceTitle>{STEPS[0]}</Tr.TraceTitle></Tr.TraceLine><Tr.TraceLine status="running"><Tr.TraceTitle>{STEPS[1]}</Tr.TraceTitle></Tr.TraceLine><Tr.TraceLine status="pending"><Tr.TraceTitle>{STEPS[2]}</Tr.TraceTitle></Tr.TraceLine></Tr.Trace>)],
    aceternity: [
      c("Multi Step Loader", "multi-step-loader", () => <Toggle>{(on, set) => <><Button variant="outline" className="absolute top-3 z-[101]" onClick={() => set(!on)}>{on ? "Stop" : "Start"}</Button><MultiStepLoader loading={on} duration={1200} loop loadingStates={[...STEPS, "Moving files", "Checking the result"].map((text) => ({ text }))} /></>}</Toggle>, { box: true, tall: true }),
      c("Timeline", "timeline", () => <div className="h-[380px] w-full overflow-auto"><Timeline data={STEPS.map((t, i) => ({ title: `${i + 1}`, content: <p className="pb-10">{t}</p> }))} /></div>, { warn: "Scroll inside it. The heading text is built into the component." })],
    bits: [c("Thought Line", "ThoughtLine", () => <ThoughtLine label="Working" doneLabel="Finished" steps={STEPS} settleAfter={5} />), c("Stepper", "Stepper", () => <Stepper>{STEPS.map((t) => <Step key={t}><p>{t}</p></Step>)}</Stepper>)] },
  { id: "progress", name: "Progress", use: "How far along a task is",
    shadcn: [c("Progress", "progress", () => <ProgressDemo />)],
    aceternity: [c("Loaders", "loader", () => <div className="grid justify-items-center gap-7"><LoaderOne /><LoaderTwo /><LoaderThree /><LoaderFour /><LoaderFive text="Reading files" /></div>)],
    bits: [c("Lattice Loader", "LatticeLoader", () => <LatticeDemo />)] },
  { id: "table", name: "Table", use: "Any rows and columns",
    shadcn: [c("Table", "table", () => <Tb.Table><Tb.TableHeader><Tb.TableRow><Tb.TableHead>File</Tb.TableHead><Tb.TableHead className="text-right">GB</Tb.TableHead></Tb.TableRow></Tb.TableHeader><Tb.TableBody>{[["ubuntu-26.04.iso", "6.2"], ["holiday-video.mp4", "4.8"], ["backup.zip", "3.1"]].map(([a, b]) => <Tb.TableRow key={a}><Tb.TableCell>{a}</Tb.TableCell><Tb.TableCell className="text-right">{b}</Tb.TableCell></Tb.TableRow>)}</Tb.TableBody></Tb.Table>)], aceternity: [], bits: [] },
  { id: "changes", name: "Changes", use: "Old value to new value", shadcn: [],
    aceternity: [c("Compare", "compare", () => <Compare firstImage={DAY} secondImage={NIGHT} className="h-[200px] w-full max-w-[320px]" slideMode="hover" />)],
    bits: [c("Rewrite Diff", "RewriteDiff", () => <RewriteDiff original="The meeting is on Tuesday at 3 and bring the report" suggestion="The meeting is on Wednesday at 3 pm. Please bring the report." />)] },
  { id: "fields", name: "Fields", use: "Values you check or type",
    shadcn: [c("Field", "field, input", () => <FieldGroup><Field><FieldLabel htmlFor="s-name">Full name</FieldLabel><Input id="s-name" defaultValue="Sam Lee" /><FieldDescription>Read from an image</FieldDescription></Field><Field data-invalid><FieldLabel htmlFor="s-tot">Total</FieldLabel><Input id="s-tot" aria-invalid placeholder="0.00" /><FieldError>Enter a number</FieldError></Field></FieldGroup>)],
    aceternity: [c("Input", "input, label", () => <div className="grid w-full gap-2"><ALabel htmlFor="a-name">Full name</ALabel><AInput id="a-name" placeholder="Move the pointer over me" /></div>)],
    bits: [c("Spring Check", "SpringCheck", () => <SpringCheck label="Email me offers" />, { night: true }), c("Scrub Field", "ScrubField", () => <ScrubField label="Volume" suffix="%" defaultValue={60} min={0} max={100} />)] },
  { id: "choice", name: "Choice", use: "Pick one option", paid: "Fluid Notch",
    shadcn: [
      c("Radio Group", "radio-group", () => <RadioGroup defaultValue="a">{["Annual report 2024.docx", "report-old.pdf", "Report (1).xlsx"].map((t, i) => <Field key={t} orientation="horizontal"><RadioGroupItem value={"abc"[i]} id={`r${i}`} /><FieldLabel htmlFor={`r${i}`}>{t}</FieldLabel></Field>)}</RadioGroup>),
      c("Questionnaire", "questionnaire", () => <Toggle>{(done, set) => done ? <p>Answer sent</p> : <Q.Questionnaire items={[{ name: "file", required: true, choices: [{ value: "docx" }, { value: "pdf" }] }, { name: "how", choices: [{ value: "read" }, { value: "edit" }] }]} onSubmit={(e) => { e.preventDefault(); set(true); }}><Q.QuestionnaireProgress /><Q.QuestionnaireItem name="file" required><Q.QuestionnaireTitle>Which report?</Q.QuestionnaireTitle><Q.QuestionnaireChoices><Q.QuestionnaireChoice value="docx">Annual report 2024.docx</Q.QuestionnaireChoice><Q.QuestionnaireChoice value="pdf">report-old.pdf</Q.QuestionnaireChoice></Q.QuestionnaireChoices><Q.QuestionnaireError /></Q.QuestionnaireItem><Q.QuestionnaireItem name="how"><Q.QuestionnaireTitle>Open it to</Q.QuestionnaireTitle><Q.QuestionnaireChoices><Q.QuestionnaireChoice value="read">Read</Q.QuestionnaireChoice><Q.QuestionnaireChoice value="edit">Edit</Q.QuestionnaireChoice></Q.QuestionnaireChoices></Q.QuestionnaireItem><Q.QuestionnaireActions><Q.QuestionnairePrevious /><Q.QuestionnaireNext /><Q.QuestionnaireSubmit /></Q.QuestionnaireActions></Q.Questionnaire>}</Toggle>)],
    aceternity: [], bits: [c("Jelly Radio", "JellyRadio", () => <JellyRadio defaultValue="read" items={["Read", "Edit", "Print"].map((l) => ({ value: l.toLowerCase(), label: l }))} />), c("Glide Select", "GlideSelect", () => <div className="h-52"><GlideSelect defaultValue="desktop" options={["Desktop", "Documents", "Downloads"].map((l) => ({ value: l.toLowerCase(), label: l }))} placement="bottom" /></div>)] },
  { id: "quote", name: "Quote and source", use: "Text from a document or page, not SOVA's words",
    shadcn: [c("Hover Card", "hover-card", () => <HoverCard openDelay={100}><HoverCardTrigger asChild><Button variant="link">meeting-notes.pdf</Button></HoverCardTrigger><HoverCardContent>"The meeting moves to Wednesday." Page 2</HoverCardContent></HoverCard>)],
    aceternity: [c("Link Preview", "link-preview", () => <p>Read on <LinkPreview url="https://example.com" isStatic imageSrc={DAY} className="font-bold">example.com</LinkPreview></p>, { warn: "Shown here with a local picture. In its normal mode it sends every link to microlink.io." })],
    bits: [c("Source Stack", "SourceStack", () => <SourceStack sources={[{ title: "Meeting notes", publisher: "meeting-notes.pdf", href: "#quote", excerpt: "The meeting moves to Wednesday." }, { title: "Travel plan", publisher: "plan.docx", href: "#quote", excerpt: "Train leaves at 9:40." }]} />)] },
  { id: "preview", name: "File preview", use: "Show a file before acting on it", paid: "Folder With Files",
    shadcn: [c("Attachment", "attachment", () => <div className="grid w-full gap-3"><At.Attachment><At.AttachmentMedia><FileText /></At.AttachmentMedia><At.AttachmentContent><At.AttachmentTitle>plan.docx</At.AttachmentTitle><At.AttachmentDescription>24 KB</At.AttachmentDescription></At.AttachmentContent><At.AttachmentActions><At.AttachmentAction aria-label="Remove"><X /></At.AttachmentAction></At.AttachmentActions></At.Attachment><At.Attachment state="uploading"><At.AttachmentMedia><Image /></At.AttachmentMedia><At.AttachmentContent><At.AttachmentTitle>scan-07.png</At.AttachmentTitle><At.AttachmentDescription>Reading</At.AttachmentDescription></At.AttachmentContent></At.Attachment></div>)],
    aceternity: [], bits: [c("Folder", "Folder", () => <div className="grid h-72 place-items-center pt-16"><Folder label="Goa 2026" items={["Beach", "Fort", "Market"].map((title) => ({ title, image: DAY, alt: title }))} /></div>)] },
  { id: "notice", name: "Notice", use: "A problem and what to do about it",
    shadcn: [c("Alert", "alert", () => <Alert variant="destructive"><TriangleAlert /><AlertTitle>plan.docx is open in Word</AlertTitle><AlertDescription>Close it, then try again.</AlertDescription></Alert>)],
    aceternity: [c("Sticky Banner", "sticky-banner", () => <StickyBanner className="bg-blue-600 text-white"><p>plan.docx is open in Word. Close it, then try again.</p></StickyBanner>, { box: true })],
    bits: [c("Status Mark", "StatusMark", () => <StatusDemo />)] },
  { id: "list", name: "Plain list", use: "Fallback for data SOVA does not know",
    shadcn: [c("Item", "item", () => <It.ItemGroup>{[["Printer", "LaserJet 1020"], ["Pages left", "412"], ["Online", "Yes"]].map(([a, b]) => <It.Item key={a} variant="outline" size="sm"><It.ItemContent><It.ItemTitle>{a}</It.ItemTitle></It.ItemContent><It.ItemActions>{b}</It.ItemActions></It.Item>)}</It.ItemGroup>)], aceternity: [], bits: [] },
  { id: "bar", name: "Speaking and typing bar", use: "Where every request starts",
    shadcn: [c("Command", "command", () => <Cmd.Command className="rounded-lg border"><Cmd.CommandInput placeholder="Ask SOVA or search" /><Cmd.CommandList><Cmd.CommandEmpty>Nothing found</Cmd.CommandEmpty><Cmd.CommandGroup heading="Recent">{["Tidy Downloads", "Rename photos", "Turn on dark mode"].map((t) => <Cmd.CommandItem key={t}>{t}</Cmd.CommandItem>)}</Cmd.CommandGroup></Cmd.CommandList></Cmd.Command>)],
    aceternity: [c("Placeholders And Vanish Input", "placeholders-and-vanish-input", () => <PlaceholdersAndVanishInput placeholders={["Tidy my Downloads", "Rename my holiday photos", "Which files are largest?"]} onChange={() => {}} onSubmit={(e) => e.preventDefault()} />)],
    bits: [c("Prompt Bar", "PromptBar", () => <div className="flex h-72 w-full items-end justify-center"><PromptBar width={340} placeholder="Ask SOVA" onDictate={() => "Tidy my Downloads"} onAttach={() => "plan.docx"} /></div>)] },
  { id: "approval", name: "Approval", use: "You allow or stop an exact action",
    shadcn: [c("Alert Dialog", "alert-dialog", () => <AD.AlertDialog><AD.AlertDialogTrigger asChild><Button variant="outline">Ask me</Button></AD.AlertDialogTrigger><AD.AlertDialogContent><AD.AlertDialogHeader><AD.AlertDialogTitle>Move 14 files?</AD.AlertDialogTitle><AD.AlertDialogDescription>They go into 5 folders inside Documents.</AD.AlertDialogDescription></AD.AlertDialogHeader><AD.AlertDialogFooter><AD.AlertDialogCancel>Stop</AD.AlertDialogCancel><AD.AlertDialogAction>Move files</AD.AlertDialogAction></AD.AlertDialogFooter></AD.AlertDialogContent></AD.AlertDialog>)],
    aceternity: [], bits: [c("Agent Gate", "AgentGate", () => <AgentGate title="Move 14 files" description="They go into 5 folders inside Documents." reversible />)] },
  { id: "buttons", name: "Buttons", use: "Main and secondary actions",
    shadcn: [c("Button", "button", () => <div className="flex flex-wrap justify-center gap-2"><Button>Move files</Button><Button variant="outline">Change plan</Button><Button variant="secondary">Later</Button><Button variant="ghost">Skip</Button><Button variant="destructive">Delete</Button></div>)],
    aceternity: [c("Stateful Button", "stateful-button", () => <StatefulButton onClick={() => new Promise((r) => setTimeout(r, 1500))}>Move files</StatefulButton>)],
    bits: [c("Hold Button", "HoldButton", () => <HoldButton doneLabel="Moved">Hold to move</HoldButton>), c("Slide Commit", "SlideCommit", () => <SlideCommit label="Slide to move" doneLabel="Moved" onConfirm={() => new Promise((r) => setTimeout(r, 1200))} />), c("Fuse Button", "FuseButton", () => <FuseButton label="Move files" doneLabel="Moved" undoLabel="Undo" />)] },
  { id: "more", name: "Show more", use: "Open the rest of a long list", paid: "Expandable Card",
    shadcn: [c("Collapsible", "collapsible", () => <Collapsible className="grid w-full gap-2"><p>IMG_4000.JPG</p><p>IMG_4001.JPG</p><CollapsibleContent className="grid gap-2"><p>IMG_4002.JPG</p><p>IMG_4003.JPG</p></CollapsibleContent><CollapsibleTrigger asChild><Button variant="outline" size="sm">Show or hide 2 more</Button></CollapsibleTrigger></Collapsible>)], aceternity: [], bits: [] },
  { id: "transcript", name: "Edit transcript", use: "Fix what SOVA heard",
    shadcn: [c("Textarea", "textarea", () => <Textarea aria-label="Transcript" defaultValue="Find all invoices from December and create an Excel report" />)], aceternity: [],
    bits: [c("Ghost Complete", "GhostComplete", () => <GhostComplete width={320} defaultValue="Rename my holiday" suggestions={["Rename my holiday photos by date", "Rename my holiday folder"]} ariaLabel="Transcript" />)] },
  { id: "image", name: "Image preview", use: "Look closely at a scan or screenshot", shadcn: [],
    aceternity: [c("Lens", "lens", () => <Lens><img src={DAY} alt="Drawn landscape" className="w-full rounded-lg" /></Lens>)],
    bits: [c("Focus Lens", "FocusLens", () => <FocusLens src={DAY} alt="Drawn landscape" width={320} />)] },
  { id: "history", name: "Task history", use: "Past tasks and their results", paid: "Simple Sidebar",
    shadcn: [c("Sidebar", "sidebar", () => <Sb.SidebarProvider className="min-h-0"><Sb.Sidebar collapsible="icon"><Sb.SidebarContent><Sb.SidebarGroup><Sb.SidebarGroupLabel>Tasks</Sb.SidebarGroupLabel><Sb.SidebarMenu>{[["Tidy Downloads", FolderIcon], ["Rename photos", Image], ["Read contract", FileText]].map(([t, Icon]: any) => <Sb.SidebarMenuItem key={t}><Sb.SidebarMenuButton isActive={t === "Rename photos"}><Icon /><span>{t}</span></Sb.SidebarMenuButton></Sb.SidebarMenuItem>)}</Sb.SidebarMenu></Sb.SidebarGroup></Sb.SidebarContent></Sb.Sidebar><Sb.SidebarTrigger className="m-3" /></Sb.SidebarProvider>, { box: true, tall: true })],
    aceternity: [],
    bits: [c("Animated List", "AnimatedList", () => <AnimatedList width={320} maxHeight={260} items={["Tidy Downloads", "Rename photos", "Read contract", "Turn on dark mode", "Fill in web form", "Find large files"].map((title) => ({ title, description: "Done and checked" }))} />), c("Swipe Row", "SwipeRow", () => <div className="w-full"><SwipeRow label="Tidy Downloads" actions={[{ id: "again", label: "Again" }, { id: "remove", label: "Remove", dismiss: true }]}><span>Tidy Downloads (swipe me)</span></SwipeRow></div>)] },
  { id: "settings", name: "Settings", use: "Change how SOVA behaves",
    shadcn: [c("Switch + Tabs", "switch, tabs", () => <Tabs defaultValue="voice" className="w-full"><TabsList><TabsTrigger value="voice">Voice</TabsTrigger><TabsTrigger value="folders">Folders</TabsTrigger></TabsList><TabsContent value="voice" className="py-3"><Field orientation="horizontal"><Switch id="sw" defaultChecked /><FieldLabel htmlFor="sw">Speak replies</FieldLabel></Field></TabsContent><TabsContent value="folders" className="py-3">Documents, Downloads</TabsContent></Tabs>)],
    aceternity: [c("Tabs", "tabs", () => <div className="relative flex h-64 w-full flex-col [perspective:1000px]"><ATabs tabs={["Voice", "Folders", "Memory"].map((t) => ({ title: t, value: t, content: <div className="h-40 w-full rounded-2xl bg-neutral-800 p-6 text-white">{t} settings</div> }))} /></div>)],
    bits: [c("Squish Switch", "SquishSwitch", () => <SquishSwitch label="Speak replies" defaultChecked />), c("Elastic Slider", "ElasticSlider", () => <ElasticSlider defaultValue={60} />)] },
  { id: "tray", name: "Tray menu", use: "Quick actions from the taskbar",
    shadcn: [c("Dropdown Menu", "dropdown-menu", () => <DM.DropdownMenu><DM.DropdownMenuTrigger asChild><Button variant="outline">Open menu</Button></DM.DropdownMenuTrigger><DM.DropdownMenuContent><DM.DropdownMenuItem>New task</DM.DropdownMenuItem><DM.DropdownMenuItem>History</DM.DropdownMenuItem><DM.DropdownMenuSeparator /><DM.DropdownMenuItem>Quit SOVA</DM.DropdownMenuItem></DM.DropdownMenuContent></DM.DropdownMenu>)],
    aceternity: [c("Floating Dock", "floating-dock", () => <div className="flex h-32 items-end"><FloatingDock items={[["Home", Home], ["Speak", Mic], ["History", Inbox], ["Settings", Settings]].map(([title, Icon]: any) => ({ title, href: "#tray", icon: <Icon className="size-full" /> }))} /></div>)],
    bits: [c("Dock", "Dock", () => <div className="relative h-40 w-full"><Dock items={[["Home", Home], ["Speak", Mic], ["History", Inbox], ["Settings", Settings]].map(([label, Icon]: any) => ({ label, icon: <Icon size={I} />, onClick: () => {} }))} /></div>), c("Branched Menu", "BranchedMenu", () => <BranchedMenu defaultOpen={0} items={[{ label: "Tasks", children: [{ label: "New", value: "new" }, { label: "History", value: "history" }] }, { label: "SOVA", children: [{ label: "Settings", value: "settings" }, { label: "Quit", value: "quit" }] }]} />, { night: true })] },
  { id: "notifications", name: "Notifications", use: "Tell you when a task finishes", paid: "Dynamic Island",
    shadcn: [c("Sonner", "sonner", () => <Button variant="outline" onClick={() => toast("Downloads is tidy", { description: "312 files sorted", action: { label: "Open", onClick: () => {} } })}>Show toast</Button>)],
    aceternity: [c("Notch", "notch", () => <Notch items={[{ id: "voice", label: "Voice", icon: <Mic size={I} />, options: [{ id: "on", label: "On" }, { id: "off", label: "Off" }] }, { id: "mode", label: "Mode", icon: <Settings size={I} />, options: [{ id: "ask", label: "Ask first" }, { id: "read", label: "Read only" }] }]} />, { box: true, tall: true })],
    bits: [c("Swipe Toast", "SwipeToast", () => <Toggle>{(shut, set) => <div className="grid min-h-28 justify-items-center gap-4">{shut ? <Button variant="outline" onClick={() => set(false)}>Show toast</Button> : <SwipeToast inline title="Downloads is tidy" description="312 files sorted" actionLabel="Open" onClose={() => set(true)} duration={8000} />}</div>}</Toggle>)] },
  { id: "shortcut", name: "Shortcut", use: "Show or pick the talk keys",
    shadcn: [c("Kbd", "kbd", () => <KbdGroup><Kbd>Ctrl</Kbd><Kbd>Alt</Kbd><Kbd>Space</Kbd></KbdGroup>)],
    aceternity: [c("Keyboard", "keyboard", () => <div className="w-full overflow-x-auto"><Keyboard showPreview /></div>)], bits: [] },
  { id: "empty", name: "Empty state", use: "Nothing here yet", paid: "Empty State With Cards",
    shadcn: [c("Empty", "empty", () => <Em.Empty><Em.EmptyHeader><Em.EmptyMedia variant="icon"><KeyIcon /></Em.EmptyMedia><Em.EmptyTitle>No tasks yet</Em.EmptyTitle><Em.EmptyDescription>Hold the talk keys and say what you need.</Em.EmptyDescription></Em.EmptyHeader></Em.Empty>)], aceternity: [], bits: [] },
];
export const Toasts = Toaster;

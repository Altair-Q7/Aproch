"use client";

import { motion, useReducedMotion } from "framer-motion";
import Button from "@/components/ui/Button";
import { useBooking } from "@/context/BookingContext";
import {
  getPsychologistBySlug,
  getDefaultPsychologist,
  formatSessionFee,
} from "@/lib/psychologists";
import {
  getNutritionistBySlug,
  getDefaultNutritionist,
} from "@/lib/nutritionists";
import {
  formatNutritionFee,
  getNutritionOfferById,
} from "@/lib/nutrition";
import { introductorySession, formatSessionEndTime } from "@/lib/sessions";
import { formatDisplayDate } from "@/lib/calendar";
import { getWhatsAppUrl } from "@/lib/whatsapp";

export default function Step5Confirmation({ reference }: { reference: string }) {
  const {
    service,
    psychologistSlug,
    nutritionistSlug,
    nutritionOfferId,
    date,
    timeSlot,
    sessionMode,
  } = useBooking();
  const shouldReduceMotion = useReducedMotion();
  const isNutrition = service === "nutrition";

  const psychologist =
    (psychologistSlug && getPsychologistBySlug(psychologistSlug)) ||
    getDefaultPsychologist();
  const nutritionist =
    (nutritionistSlug && getNutritionistBySlug(nutritionistSlug)) ||
    getDefaultNutritionist();

  const offer = isNutrition ? getNutritionOfferById(nutritionOfferId) : null;
  const session = introductorySession;
  if (!date || !timeSlot) return null;
  if (isNutrition && !offer) return null;

  const duration = isNutrition ? offer!.duration : session.duration;
  const endTime = formatSessionEndTime(timeSlot, duration);
  const modeLabel =
    sessionMode === "video"
      ? "Video call (Google Meet)"
      : "Audio call (Google Meet)";

  const details = isNutrition
    ? [
        { label: "Dietitian", value: nutritionist.name },
        { label: "Offer", value: offer!.label },
        { label: "Date", value: formatDisplayDate(date) },
        { label: "Time", value: `${timeSlot} – ${endTime}` },
        { label: "Fee", value: formatNutritionFee(offer!.price) },
        { label: "Mode", value: modeLabel },
      ]
    : [
        { label: "Psychologist", value: psychologist.name },
        { label: "Date", value: formatDisplayDate(date) },
        { label: "Time", value: `${timeSlot} – ${endTime}` },
        {
          label: "Session",
          value: `${session.label} (${session.duration} min)`,
        },
        {
          label: "Session fee",
          value: formatSessionFee(psychologist.sessionFee),
        },
        { label: "Mode", value: modeLabel },
      ];

  return (
    <div className="mx-auto max-w-[520px] text-center">
      <motion.div
        initial={shouldReduceMotion ? false : { scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ type: "spring", duration: 0.5 }}
        className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-primary/10 md:h-20 md:w-20"
      >
        <svg
          className="h-8 w-8 text-primary md:h-10 md:w-10"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M5 13l4 4L19 7"
          />
        </svg>
      </motion.div>

      <h2 className="mt-4 font-display text-xl font-bold text-dark-text md:mt-6 md:text-2xl">
        Booking request received
      </h2>
      <p className="mt-2 text-sm leading-relaxed text-body-text md:text-base">
        The Aproch team will confirm availability and payment details on WhatsApp.
      </p>

      <div className="mt-5 rounded-3xl border border-border/80 bg-white p-4 text-left text-xs shadow-[0_12px_40px_rgba(26,26,26,0.05)] md:mt-8 md:p-6 md:text-sm">
        <dl className="space-y-2.5 md:space-y-3">
          {[{ label: "Request reference", value: reference }, ...details].map(({ label, value }) => (
            <div
              key={label}
              className="flex flex-col gap-0.5 border-b border-border pb-2.5 last:border-0 last:pb-0 md:flex-row md:justify-between md:gap-4 md:border-0 md:pb-0"
            >
              <dt className="text-xs font-medium text-muted md:text-sm md:font-normal">
                {label}
              </dt>
              <dd className="text-sm text-dark-text md:text-right">{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      <div className="mt-5 flex flex-col gap-2.5 sm:flex-row sm:justify-center md:mt-8 md:gap-3">
        <Button
          variant="outline"
          href={getWhatsAppUrl(`Hi Aproch, I’m following up on booking request ${reference}.`)}
          className="!inline-flex !px-4 !py-2.5 text-xs md:!px-6 md:!py-3 md:text-sm"
        >
          Continue on WhatsApp
        </Button>
        <Button
          href="/"
          variant="primary"
          className="!px-4 !py-2.5 text-xs md:!px-6 md:!py-3 md:text-sm"
        >
          Back to Home
        </Button>
      </div>
    </div>
  );
}

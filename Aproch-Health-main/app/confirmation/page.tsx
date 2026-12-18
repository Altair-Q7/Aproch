"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import MinimalHeader from "@/components/layout/MinimalHeader";
import StepIndicator from "@/components/booking/StepIndicator";
import Step5Confirmation from "@/components/booking/Step5Confirmation";
import {
  BookingProvider,
  loadBookingFromSession,
} from "@/context/BookingContext";
import type { BookingState } from "@/types";

function getSavedBooking(): BookingState | null {
  const complete = sessionStorage.getItem("bookingComplete") === "true";
  if (!complete) return null;
  const saved = loadBookingFromSession();
  if (!saved?.date || !saved.timeSlot) return null;

  const service = saved.service ?? "therapy";
  if (service === "nutrition") {
    if (!saved.nutritionOfferId) return null;
    return { ...saved, service, currentStep: 6 };
  }

  if (!saved.sessionType) return null;
  return { ...saved, service: "therapy", currentStep: 5 };
}

function ConfirmationInner({ reference }: { reference: string }) {
  return (
    <>
      <MinimalHeader />
      <div className="min-h-screen bg-hero-cream">
        <StepIndicator />
        <div className="mx-auto max-w-[800px] px-4 py-6 md:py-8 lg:px-6 lg:py-12">
          <Step5Confirmation reference={reference} />
        </div>
      </div>
    </>
  );
}

export default function ConfirmationPage() {
  const router = useRouter();
  const [saved, setSaved] = useState<{ booking: BookingState; reference: string } | null>(null);

  useEffect(() => {
    const data = getSavedBooking();
    const reference = sessionStorage.getItem("aprochBookingReference");
    if (!data || !reference) router.replace("/book");
    else {
      // Reading sessionStorage on mount — client-only bootstrap
      // eslint-disable-next-line react-hooks/set-state-in-effect -- sync external store (sessionStorage) into React state
      setSaved({ booking: data, reference });
    }
  }, [router]);

  if (!saved) return null;

  return (
    <BookingProvider initialState={saved.booking}>
      <ConfirmationInner reference={saved.reference} />
    </BookingProvider>
  );
}

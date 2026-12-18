"use client";

import Image from "next/image";
import Card from "@/components/ui/Card";
import { useBooking } from "@/context/BookingContext";
import { nutritionBookingEnabled } from "@/lib/booking-policy";
import type { ServiceId } from "@/types";

const options: {
  id: ServiceId;
  title: string;
  description: string;
  image: string;
  imageAlt: string;
}[] = [
  {
    id: "therapy",
    title: "Therapy",
    description:
      "Book an online session with a psychologist — introductory conversation, video or audio.",
    image: "/images/service-therapy.jpg",
    imageAlt: "Therapy session illustration",
  },
  {
    id: "nutrition",
    title: "Food & Nutrition",
    description:
      "Choose a consultation or 1-month package with a clinical dietitian.",
    image: "/images/service-nutrition.jpg",
    imageAlt: "Nutrition bowl illustration",
  },
];

export default function StepServiceSelect() {
  const { setService } = useBooking();

  const handleSelect = (id: ServiceId) => {
    setService(id);
  };

  return (
    <div>
      <h2 className="font-display text-xl font-semibold text-dark-text md:text-2xl">
        What would you like to book?
      </h2>
      <p className="mt-2 text-sm leading-relaxed text-body-text md:text-base">
        Choose a service to continue. You can change this later by starting a
        new booking.
      </p>

      <div className="mt-5 flex flex-col gap-3 md:mt-8 md:gap-4">
        {options.map((option) => {
          const enabled = option.id !== "nutrition" || nutritionBookingEnabled;
          return (
          <Card
            key={option.id}
            onClick={enabled ? () => handleSelect(option.id) : undefined}
            hover={enabled}
            className={`p-4 text-left md:p-5 ${enabled ? "" : "opacity-70"}`}
          >
            <div className="flex items-start gap-3 md:gap-4">
              <span className="relative flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-[#f7f5f2] ring-1 ring-border/60 md:h-14 md:w-14">
                <Image
                  src={option.image}
                  alt={option.imageAlt}
                  width={56}
                  height={56}
                  className="h-full w-full object-contain p-1"
                />
              </span>
              <div className="min-w-0">
                <p className="font-semibold text-dark-text md:text-lg">
                  {option.title}
                </p>
                <p className="mt-1 text-sm leading-relaxed text-body-text">
                  {enabled ? option.description : "Online booking is currently unavailable."}
                </p>
              </div>
            </div>
          </Card>
          );
        })}
      </div>
    </div>
  );
}

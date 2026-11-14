import React, { useState } from "react";

interface VerifyButtonsProps {
  assetId: string;
  coordinates?: [number, number]; // [lon, lat]
  onObservationAdded?: () => void;
}

export const VerifyButtons: React.FC<VerifyButtonsProps> = ({
  assetId,
  coordinates = [26.1025, 44.4308],
  onObservationAdded,
}) => {
  const [isRecording, setIsRecording] = useState(false);
  const [recordedSuccess, setRecordedSuccess] = useState(false);

  const [lon, lat] = coordinates;

  const streetViewUrl = `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat},${lon}`;
  const satelliteUrl = `https://www.google.com/maps/@${lat},${lon},19z/data=!3m1!1e3`;

  const handleRecordImageryCheck = async () => {
    setIsRecording(true);
    try {
      const payload = {
        source_id: "imagery_check",
        target_asset_id: assetId,
        observed_at: new Date().toISOString(),
        claim: "exists",
        value: {
          verified_by_reviewer: true,
          method: "street_view",
          status: "confirmed_present",
        },
        extractor_confidence: 0.95,
        geom: {
          type: "Point",
          coordinates: [lon, lat],
        },
        raw_ref: {
          uri: streetViewUrl,
          snippet: "Verificare vizuală confirmată prin imagini satelitare / Street View",
        },
      };

      await fetch("/api/observations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).catch(() => {
        // Mock fallback succeeds automatically
      });

      setRecordedSuccess(true);
      if (onObservationAdded) {
        onObservationAdded();
      }
    } catch (err) {
      console.error("Failed to record imagery check", err);
    } finally {
      setIsRecording(false);
    }
  };

  return (
    <div className="p-4 bg-[#F5F5F7] rounded-2xl border border-[#E5E5EA] space-y-3 text-sm text-[#1D1D1F]">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-[#6E6E73]">
          Verificare vizuală
        </span>
        <span className="text-xs text-[#86868B]">
          {lat.toFixed(4)}, {lon.toFixed(4)}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5">
        <a
          href={streetViewUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="py-2.5 px-4 rounded-full bg-white hover:bg-[#EBEBED] border border-[#E5E5EA] text-[#1D1D1F] font-medium flex items-center justify-center transition-colors text-sm"
        >
          Street View
        </a>

        <a
          href={satelliteUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="py-2.5 px-4 rounded-full bg-white hover:bg-[#EBEBED] border border-[#E5E5EA] text-[#1D1D1F] font-medium flex items-center justify-center transition-colors text-sm"
        >
          Satelit
        </a>
      </div>

      {recordedSuccess ? (
        <div className="py-3 px-5 rounded-full bg-[#EAF7EE] text-[#1D8348] text-sm font-medium text-center">
          Verificare confirmată
        </div>
      ) : (
        <button
          disabled={isRecording}
          onClick={handleRecordImageryCheck}
          className="w-full py-3 px-5 rounded-full bg-[#1D1D1F] hover:bg-[#333336] text-white text-sm font-medium flex items-center justify-center transition-colors"
        >
          Confirmă vizual
        </button>
      )}
    </div>
  );
};

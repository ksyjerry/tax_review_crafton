"use client";

import { useImperativeHandle, forwardRef } from "react";
import { Viewer, Worker, SpecialZoomLevel } from "@react-pdf-viewer/core";
import { defaultLayoutPlugin } from "@react-pdf-viewer/default-layout";
import { pageNavigationPlugin } from "@react-pdf-viewer/page-navigation";

import "@react-pdf-viewer/core/lib/styles/index.css";
import "@react-pdf-viewer/default-layout/lib/styles/index.css";

export interface PdfViewerHandle {
  goToPage: (page: number) => void;
}

interface PdfViewerProps {
  url: string;
}

export const PdfViewer = forwardRef<PdfViewerHandle, PdfViewerProps>(
  function PdfViewer({ url }, ref) {
    const pageNavigationPluginInstance = pageNavigationPlugin();
    const { jumpToPage } = pageNavigationPluginInstance;

    const defaultLayoutPluginInstance = defaultLayoutPlugin({
      sidebarTabs: () => [],  // 사이드 패널 숨김
    });

    useImperativeHandle(
      ref,
      () => ({
        goToPage: (page: number) => {
          // page는 1-based, jumpToPage는 0-based
          jumpToPage(page - 1);
        },
      }),
      [jumpToPage]
    );

    return (
      <div className="h-full [&_.rpv-core\_\_viewer]:h-full">
        <Worker workerUrl="/pdf.worker.min.js">
          <Viewer
            fileUrl={url}
            plugins={[defaultLayoutPluginInstance, pageNavigationPluginInstance]}
            defaultScale={SpecialZoomLevel.PageWidth}
          />
        </Worker>
      </div>
    );
  }
);

from io import BytesIO
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from xml.sax.saxutils import escape

def report_pdf(metrics,source,site):
    b=BytesIO(); st=getSampleStyleSheet(); story=[Paragraph('DrainSmart | Scenario analysis',st['Title']),Paragraph('Simulation only; no site-specific validation.',st['Normal']),Spacer(1,10),Paragraph(escape(str(source)),st['Normal']),Paragraph(escape(str(site)),st['Normal']),Spacer(1,12)]
    rows=[['Action','Peak cm','Hours >=15','Recovery h','Effort']]
    for _,r in metrics.iterrows(): rows.append([r.action,f'{r.peak_cm:.2f}',str(r.hours_high),'Censored' if r.recovery_hours!=r.recovery_hours else str(r.recovery_hours),r.effort])
    t=Table(rows,colWidths=[160,65,65,78,60],repeatRows=1);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#16465a')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.whitesmoke,colors.white]),('FONTSIZE',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),7)]));story.extend([t,Spacer(1,12),Paragraph('Ranking: peak depth reduction, duration reduction, then indicative effort. Recovery is censored if water remains after 48 dry hours. Pump assumes a separate outlet. These results are illustrative engineering comparisons, not construction recommendations.',st['Normal'])]); SimpleDocTemplate(b).build(story);return b.getvalue()

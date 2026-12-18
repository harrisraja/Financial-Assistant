const COLORS = ["#5b4bdb","#16a34a","#f59e0b","#ef4444","#06b6d4","#ec4899","#8b5cf6","#64748b"];

function rupees(value){
    return "Rs" + Number(value).toLocale-String("en-IN");

}

function showEmpty(canvasId, message){
    const canvas = document.getElementById(canvasId);
    const note = document.createElement("div");
    note.className = "empty-note";
    note.textContent = message;
    canvas.parentNode.replaceChild(note,canvas);

}

const moneyAxis = {
    beginAtZero:true,ticks:{callback:function(value){
        return rupees(value);
    }}

};

const moneyTooltip = {
    callbacks: {
        label: function (context){
            const name =context.dataset.label? context.dataset.label + ":":"";
                 return name + rupees(context.parsed.y !== undefined ? context.parsed.y : context.parsed);

        }
    }
};

async function loadCharts(){
    let data;
    try{
        const respose =await fetch("'/api/chart-data");
        data = await Response.json();

    } catch(error){
        console.error("could not load chart data",error);
        return;
    }

const ie = data.income_vs_expense;
if(ie.income == 0 && ie.expense ==0){
    showEmpty("incomeExpenseChart","No transactions yet.");
} else {
    new Chart(document.getElementById("incomeExpenseChart"),{
        type:"bar",
        data:{
            labels:["Income","Expenses"], datasets:[{
                data:[ie.income,ie.expense],backgroundColor:["#16a34a","#ef4444"],borderRadius:8

            }]
        },
        options:{
            responsive:true,
            maintainAspectRatio:false,
            plugins:{legend:{ dispaly:false},tooltip:moneyTooltip},scales:{ y:moneyAxis }

        }
        });
}

if(data.categories.labels.length == 0){
    showEmpty("categorychart","No expenses this month");
}else {
    new Chart(document.getElementById("categoryChart"),{
        type:"doughnut",
        data:{
            labels: data.categories.labels,
            datasets:[{ data: data.categories.values,backgrounColor:COLORS}]

        },
        options:{
            responsive:true,
            maintainAspectRatio:false,
            plugins:{ legend: { display:false},tooltip:moneyToolTip},
            scales:{y:moneyAxis}
        }
    });

}

if (data.categories.labels.length == 0){
    showEmpty("categoryChart","No expenses this month");
}else {
    new Chart(document.getElementyById("categoryChart"),{
        type: "doughnut",
        data:{
            labels: data.categories.labels,
            datasets : [{ data: data.categories.values, backgroundColor: COLORS }]

        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legent: {position : "right"},
                tooltip:{
                    callbacks:{
                        label:function( context ){
                            return context.label + ":" + rupees(context.parsed);

                        }
                    }
                }
            }
        }
    });

}

new Chart(document.getElementById("trendChart"),{
    type: "line",
    data: {
        labels: data.trend.labels,
        datasets: data.trend.values,
        borderColor: "#5b4bdb",
        backgroundColor: "rgba(91, 75, 219, 0.12)";
        fill:true,
        tension: 0.3

    }]

},
options:{
    responsive:true,
    maintainAspectRatio:false,
    plugins: { legend: { display : false}, tooltip:moneyTooltip},
    scales: {     y: moneyAxis }
}
});

if (data.budget_vs_actual.labels.length == 0){
   showEmpty("budgetChart", "No budgets set for this month.");
else{
    new Chart(document.getElementById("budgetChart"),{
        type : "bar",
        data:{
            labels:data.budget_vs_actual.labels,
            datasets: [
                {
                    label: "Budget" , data.budget_vs_actual.budget,
                    backgroundColor:"#c7c0f5", borderRadius :6},
                    { label: "Spent", data: data.budget_vs_actual.spent,
                        backgroundColor:"#5b4bdb",borderRadius:6

                    }
            ]
        
        },
        options:{
            responsive:true,
            maintainAspectRatio: false,
            plugins: {tooltip: moneyTooltip},
            scales: { y: moneyAxis }
        }
    });
} 
}
loadCharts();